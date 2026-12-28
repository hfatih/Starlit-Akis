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
uintptr_t SetClassLongPtrW(void*,int,intptr_t);
typedef struct { unsigned int a; unsigned short b,c; unsigned char d[8]; } AK_GUID;
typedef struct { AK_GUID fmt; unsigned int id; } AK_KEY;
typedef struct { unsigned short type,a,b,c; const wchar_t* text; void* unused; } AK_VARIANT;
typedef struct AK_STORE AK_STORE;
typedef struct {
    void* query; void* addref;
    unsigned long (*release)(AK_STORE*);
    void* count; void* at; void* get;
    long (*set)(AK_STORE*,const AK_KEY*,const AK_VARIANT*);
    long (*commit)(AK_STORE*);
} AK_STORE_VT;
struct AK_STORE { AK_STORE_VT* vt; };
long SHGetPropertyStoreForWindow(void*,const AK_GUID*,AK_STORE**);
long CoInitializeEx(void*,unsigned long);
void CoUninitialize(void);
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
-- An explicit window identity keeps taskbar groups and pinned launches on Akis.exe.
local shell,ole=ffi.load("shell32"),ffi.load("ole32")
local store_id=ffi.new("AK_GUID",{0x886d8eeb,0x8cf2,0x4446,{0x8d,0x02,0xcd,0xba,0x1d,0xbd,0xcf,0x99}})
local app_id=ffi.new("AK_GUID",{0x9f4c2855,0x9f79,0x4b39,{0xa8,0xd0,0xe1,0xd4,0x2d,0xe1,0xd5,0xf3}})
local task_window
local function taskbar(h,clear)
    if not owned(h) then return false end
    local folder=mp.command_native({"expand-path","~~/pencere.lua"}):gsub("/","\\"):match("^(.*)\\[^\\]+\\pencere%.lua$")
    if not folder then return false end
    local exe=folder.."\\Akis.exe"
    -- PKEY_AppUserModel: command, icon, display name, then ID (triggers regrouping).
    local values={wide('"'..exe..'"'),wide(exe..",-1"),wide("Starlit Akış"),wide("Starlit.Akis.Player")}
    local ptr=ffi.new("AK_STORE*[1]")
    local key=ffi.new("AK_KEY")
    key.fmt=app_id
    local v=ffi.new("AK_VARIANT")
    local initialized=ole.CoInitializeEx(nil,0)>=0
    local ok=shell.SHGetPropertyStoreForWindow(h,store_id,ptr)>=0
    if ok then
        local store=ptr[0]
        for i=1,4 do
            key.id=i+1
            if not clear then v.type=31;v.text=values[i] end -- VT_LPWSTR or VT_EMPTY
            if store.vt.set(store,key,v)<0 then ok=false;break end
        end
        if ok then ok=store.vt.commit(store)>=0 end
        store.vt.release(store)
    end
    if initialized then ole.CoUninitialize() end
    return ok
end
mp.register_event("shutdown",function()
    if task_window then taskbar(task_window,true) end
end)

local icons,installed={},nil
local function set_icon()
    local h=window()
    if not h then return end
    local dpi=tonumber(user.GetDpiForWindow(h))
    local key=tostring(h).."/"..dpi
    if task_window~=h and taskbar(h,false) then task_window=h end
    if installed==key then return end
    local path=wide(mp.command_native({"expand-path","~~/../akis.ico"}))
    for k=0,1 do
        local size=math.floor((k==0 and 16 or 32)*math.max(96,dpi)/96+.5)
        if icons[size]==nil then icons[size]=user.LoadImageW(nil,path,1,size,size,16) end
        if icons[size]==nil then return end
        local icon=ffi.cast("intptr_t",icons[size])
        -- Explorer can fall back to the window class even after WM_SETICON.
        user.SetClassLongPtrW(h,k==0 and -34 or -14,icon)
        if user.SendMessageTimeoutW(h,128,k,icon,2,250,nil)==0 then return end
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
-- Local, read-only video context. One consenting player per Windows session.
-- No control pipe. Closing the last handle destroys the pagefile-backed view.
ffi.cdef[[
void* CreateEventW(void*,int,int,const wchar_t*);
void* CreateFileMappingW(void*,void*,unsigned long,unsigned long,unsigned long,const wchar_t*);
void* MapViewOfFile(void*,unsigned long,unsigned long,unsigned long,size_t);
int UnmapViewOfFile(const void*);
int CloseHandle(void*);
unsigned long GetLastError(void);
void SetLastError(unsigned long);
unsigned long long GetTickCount64(void);
unsigned int GetDriveTypeW(const wchar_t*);
]]
local bridge,utils={},require "mp.utils"
-- Only indicates that a compatible bridge is running. Never contains media data.
local ready=kernel.CreateEventW(nil,1,0,wide("Local\\Starlit.Akis.Ready.v1"))
mp.register_event("shutdown",function() if ready~=nil then kernel.CloseHandle(ready);ready=nil end end)
local mapping,header,timer,source,fullpath,session
local audio_session,audio_track,old_keep,old_pause
local function embedded_audio()
    if mp.get_property_bool("current-tracks/audio/external",true) then return nil end
    return mp.get_property_number("current-tracks/audio/id")
end
local function stop_share(restore)
    audio_session,audio_track=nil,nil
    if timer then timer:kill();timer=nil end
    if header then
        header[0]=0
        ffi.fill(header+1,65532)
        kernel.UnmapViewOfFile(header)
        header=nil
    end
    if mapping then kernel.CloseHandle(mapping);mapping=nil end
    -- File-local options reset automatically on unload. Explicit revocation
    -- restores the user's previous EOF behaviour only for this same file.
    if restore==true and source==mp.get_property("path") and old_keep then
        mp.set_property("file-local-options/keep-open-pause",old_pause)
        mp.set_property("file-local-options/keep-open",old_keep)
    end
    old_keep,old_pause=nil,nil
    source,fullpath,session=nil,nil,nil
end
local function publish()
    if not header then return end
    if source~=mp.get_property("path") then stop_share();return end
    local sub=mp.get_property_bool("sub-visibility") and mp.get_property("sub-text","") or ""
    if audio_session and audio_track~=embedded_audio() then audio_session,audio_track=nil,nil end
    local sid
    if mp.get_property_bool("sub-visibility") and not mp.get_property_bool("current-tracks/sub/external",true) then
        sid=mp.get_property_number("current-tracks/sub/id")
    end
    local json=utils.format_json({
        player_version="0.10.0", subtitle_track=sid, subtitle_delay=sid and mp.get_property_number("sub-delay",0),
        audio_session=audio_session,audio_track=audio_track,
        session=session, tick=tonumber(kernel.GetTickCount64()), pid=tonumber(pid),
        path=fullpath, track=mp.get_property_number("vid"),
        position=mp.get_property_number("time-pos"), duration=mp.get_property_number("duration"),
        eof=mp.get_property_bool("eof-reached",false), paused=mp.get_property_bool("pause"),
        fps=mp.get_property_number("container-fps"),
        width=mp.get_property_number("width"), height=mp.get_property_number("height"),
        subtitle=#sub<=8192 and sub or ""
    })
    if not json or #json>65528 then stop_share(true);return end
    -- Odd revisions are in progress. Readers verify the same even revision twice.
    header[0]=header[0]+1
    header[1]=#json
    ffi.copy(header+2,json,#json)
    header[0]=header[0]+1
end
function bridge.active() return header~=nil end
function bridge.audio_active() return header~=nil and audio_session~=nil end
function bridge.toggle_audio()
    if not header then return "Önce bu videoyu paylaş" end
    if audio_session then
        audio_session,audio_track=nil,nil
        publish()
        return "Ses analizi kapatıldı"
    end
    audio_track=embedded_audio()
    if not audio_track then return "Videodaki bir ses parçasını seç" end
    audio_session=tostring(mp.get_time())
    publish()
    return "MCP  ·  Konuşma metni ve ses etiketleri paylaşılabilir"
end
function bridge.toggle()
    if header then stop_share(true);return "MCP paylaşımı durdu" end
    local p=mp.get_property("path","")
    if p=="" or p:find("://",1,true) or not mp.get_property_number("width") then
        return "Önce yerel bir video aç"
    end
    local full=mp.command_native({"normalize-path",p})
    local drive=full and full:match("^%a:[/\\]")
    if not drive or kernel.GetDriveTypeW(wide(drive))==4 or not utils.file_info(full) then
        return "Yalnızca yerel videolar paylaşılabilir"
    end
    local name=wide("Local\\Starlit.Akis.Video.v1")
    kernel.SetLastError(0)
    mapping=kernel.CreateFileMappingW(ffi.cast("void*",-1),nil,4,0,65536,name)
    local err=kernel.GetLastError()
    if mapping==nil then return "MCP bağlantısı açılamadı" end
    if err==183 then stop_share();return "Başka bir Akış penceresi paylaşılıyor" end
    header=ffi.cast("uint32_t*",kernel.MapViewOfFile(mapping,2,0,0,65536))
    if header==nil then stop_share();return "MCP bağlantısı açılamadı" end
    source,fullpath,session=p,full,tostring(pid).."-"..tostring(mp.get_time())
    publish()
    if not header then return "Video bilgileri okunamadı" end
    old_keep=mp.get_property("keep-open","no")
    old_pause=mp.get_property("keep-open-pause","yes")
    mp.set_property("file-local-options/keep-open","always")
    mp.set_property("file-local-options/keep-open-pause","yes")
    timer=mp.add_periodic_timer(.2,publish)
    return "MCP açık  ·  Bu videonun kareleri ve altyazısı paylaşılabilir"
end
mp.register_event("start-file",stop_share)
mp.register_event("end-file",stop_share)
mp.register_event("shutdown",stop_share)

return {mcp=bridge,begin=drag_start,move=drag_to,held=function()return user.GetAsyncKeyState(1)<0 end}
