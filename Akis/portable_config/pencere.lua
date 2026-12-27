-- SPDX-License-Identifier: GPL-3.0-only
-- Only the current mpv window is eligible for icon and position changes.
local ffi=require "ffi"
local user,kernel=ffi.load("user32"),ffi.load("kernel32")
ffi.cdef[[
typedef struct { int x,y; } AK_POINT;
typedef struct { int left,top,right,bottom; } AK_RECT;
unsigned long GetCurrentProcessId(void);
int MultiByteToWideChar(unsigned int,unsigned long,const char*,int,wchar_t*,int);
unsigned long GetWindowThreadProcessId(void*, unsigned long*);
int GetWindowRect(void*,AK_RECT*);
int GetCursorPos(AK_POINT*);
int SetWindowPos(void*,void*,int,int,int,int,unsigned int);
int IsZoomed(void*);
short GetAsyncKeyState(int);
void* LoadImageW(void*,const wchar_t*,unsigned int,int,int,unsigned int);
intptr_t SendMessageTimeoutW(void*,unsigned int,uintptr_t,intptr_t,unsigned int,unsigned int,uintptr_t*);
void* FindWindowExW(void*,void*,const wchar_t*,const wchar_t*);
unsigned int GetDpiForWindow(void*);
]]
local function wide(s)
    local v=ffi.new("wchar_t[?]",#s+1)
    assert(kernel.MultiByteToWideChar(65001,0,s,-1,v,#s+1)>0)
    return v
end
local pid=kernel.GetCurrentProcessId()
local function owned(h)
    if h==nil then return false end
    local owner=ffi.new("unsigned long[1]")
    return user.GetWindowThreadProcessId(h,owner)~=0 and owner[0]==pid
end
local function window()
    if mp.get_property_number("wid",-1)~=-1 then return end
    local h=ffi.cast("void*",mp.get_property_number("window-id",0))
    if owned(h) then return h end
    local cls=wide("mpv")
    h=nil
    repeat
        h=user.FindWindowExW(nil,h,cls,nil)
        if owned(h) then return h end
    until h==nil
end
local icons,installed={},nil
local function set_icon()
    local h=window()
    if not h then return end
    local dpi=tonumber(user.GetDpiForWindow(h))
    local key=tostring(h).."/"..dpi
    if installed==key then return end
    local path=wide(mp.command_native({"expand-path","~~/../akis.ico"}))
    for k=0,1 do
        local size=math.floor((k==0 and 16 or 32)*math.max(96,dpi)/96+.5)
        if icons[size]==nil then icons[size]=user.LoadImageW(nil,path,1,size,size,16) end
        if icons[size]==nil or user.SendMessageTimeoutW(h,128,k,ffi.cast("intptr_t",icons[size]),2,250,nil)==0 then return end
    end
    installed=key
    mp.msg.info("Akış simgesi ayarlandı, DPI "..dpi)
end
mp.observe_property("window-id","native",set_icon)
mp.observe_property("display-hidpi-scale","native",set_icon)
mp.register_event("file-loaded",set_icon)
mp.add_timeout(.55,set_icon)

local function cursor()
    local p=ffi.new("AK_POINT")
    if user.GetCursorPos(p)~=0 then return p.x,p.y end
end
local function bounds(h)
    local r=ffi.new("AK_RECT")
    if user.GetWindowRect(h,r)~=0 then return r end
end
local function drag_start(x,y)
    local h=window()
    if not h then return end
    local r=bounds(h)
    if not r then return end
    if not x then x,y=cursor() end
    if not x then return end
    return {h=h,x=x,y=y,dx=x-r.left,dy=y-r.top,
        fx=(x-r.left)/math.max(1,r.right-r.left),fy=(y-r.top)/math.max(1,r.bottom-r.top)}
end
local function drag_to(s,x,y)
    if not s or not owned(s.h) then return false end
    if not x then x,y=cursor() end
    if not x then return false end
    if not s.moved then
        if math.abs(x-s.x)<5 and math.abs(y-s.y)<5 then return false end
        s.moved=true
        local full=mp.get_property_bool("fullscreen")
        if full or user.IsZoomed(s.h)~=0 or mp.get_property_bool("window-maximized") then
            s.restore=mp.get_time()
            -- Restoring a maximized or fullscreen window is asynchronous.
            local function finish()
                if not s.restore or not owned(s.h) then return end
                drag_to(s,s.latestX,s.latestY)
                if s.restore and mp.get_time()-s.restore<.8 then mp.add_timeout(.025,finish) end
            end
            mp.add_timeout(.075,finish)
            mp.set_property_bool("fullscreen",false)
            mp.set_property_bool("window-maximized",false)
        end
    end
    s.latestX,s.latestY=x,y
    if s.restore then
        if mp.get_time()-s.restore<.075 then return true end
        if mp.get_property_bool("fullscreen") or user.IsZoomed(s.h)~=0 then return true end
        local r=bounds(s.h)
        if not r then return true end
        s.dx=math.floor((r.right-r.left)*s.fx)
        s.dy=s.dy<48 and s.dy or math.floor((r.bottom-r.top)*s.fy)
        s.restore=nil
    end
    if s.px~=x or s.py~=y then
        -- NOSIZE | NOZORDER | NOACTIVATE | ASYNCWINDOWPOS
        user.SetWindowPos(s.h,nil,x-s.dx,y-s.dy,0,0,0x4015)
        s.px,s.py=x,y
    end
    return true
end
return {begin=drag_start,move=drag_to,held=function()return user.GetAsyncKeyState(1)<0 end}
