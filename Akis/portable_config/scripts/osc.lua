-- SPDX-License-Identifier: GPL-3.0-only
-- Akış · video üstünde tek bir libass katmanı. Windows 10/11.
local assdraw, utils = require "mp.assdraw", require "mp.utils"
local get, num, flag, native = mp.get_property, mp.get_property_number, mp.get_property_bool, mp.get_property_native
local command, now = mp.commandv, mp.get_time
local floor, min, max, fmt = math.floor, math.min, math.max, string.format
local overlay = mp.create_osd_overlay("ass-events")
overlay.z = 22
local canvas, W, H, sx, sy, toolbar
local x,y,active = -1,-1,now()
local drag, sheet, hint, pressed, tap, frame
local controls, open_at = {},-1
local accent, ink, white, gray, line = "FFAEC2","290F1D","FCFDFD","DCE2E5","747B80"
local icons = {folder="", back="",fwd="",play="",pause="",mute="",sound="",
    full="",exit="", gear="",sub="",close="",mini="",max="",restore="",
    prev="",next="",chev="", check="",list="", info="",pin="",speed=""}
icons.left,icons.video,icons.chip,icons.layers,icons.brush,icons.timer="","","","","",""
icons.reset,icons.size,icons.rotate,icons.headset,icons.shuffle="","","","",""
icons.perf,icons.loop,icons.miniwin,icons.buffer="","","",""
icons.music=""
icons.homeback,icons.bookmark,icons.more,icons.one,icons.capture,icons.edit,icons.trash="","","","","","",""
icons.low,icons.mid="",""
local font = "Segoe Fluent Icons"
local function path(n) return mp.command_native({"expand-path","~~/"..n}) end
local win_ok,win=pcall(dofile,path("pencere.lua"))
if not win_ok then mp.msg.warn(tostring(win));win=nil end
local function read(n)
    local f=io.open(path(n),"rb")
    if not f then return nil end
    local s=f:read("*l"); f:close()
    return s
end
local function save(n,s)
    local f=io.open(path(n),"wb")
    if f then f:write(s); f:close() end
end
local recent=read("son.txt")
local function clamp(v,a,b) return max(a,min(v,b)) end
local function escaped(s) return mp.command_native({"escape-ass",tostring(s)}) end
local function clock(v)
    local t=max(0,floor(v or 0))
    local m,s=floor(t/60)%60,t%60
    if t>=3600 then return fmt("%d:%02d:%02d",floor(t/3600),m,s) end
    return fmt("%02d:%02d",m,s)
end
local function title(p)
    local _,s=utils.split_path(p or "")
    s=s:gsub("%.%w+$",""):gsub("%-%d%d%d%d%d%d%d%d%d%d%d%d%d$","")
    return s:gsub("^%d%d%d%d%-%d%d%-%d%d%-",""):gsub("[-_]+"," "):gsub("%s+"," ")
end
local function short(s,n)
    local k=0
    for i in s:gmatch("()[%z\1-\127\194-\244][\128-\191]*") do
        k=k+1
        if k>n then return s:sub(1,i-1).."…" end
    end
    return s
end
local function bgr(rgb) return rgb:sub(5,6)..rgb:sub(3,4)..rgb:sub(1,2) end
local function event(a,b,c,alpha,tags)
    canvas:new_event()
    canvas:append(fmt("{\\pos(%.1f,%.1f)\\bord0\\shad0\\1c&H%s&\\alpha&H%02X&%s}",
        a,b,bgr(c),alpha or 0,(tags and tags:find("an%d")) and tags or ("\\an7"..(tags or ""))))
end
local function rect(a,b,w,h,r,c,alpha,blur)
    if w<=0 or h<=0 then return end
    event(a,b,c,alpha,blur and "\\blur"..blur or "")
    canvas:draw_start()
    if r>0 then canvas:round_rect_cw(0,0,w,h,min(r,w/2,h/2))
    else canvas:rect_cw(0,0,w,h) end
    canvas:draw_stop()
end
local function text(a,b,s,size,c,align,face)
    event(a,b,c,0,fmt("\\an%d\\fn%s\\fs%.1f\\q2\\b0",align or 5,face or "Segoe UI",size))
    canvas:append(escaped(s))
end
local function icon(a,b,s,size,c)
    if s=="miniwin" then
        event(a-9,b-7,c or white,0)
        canvas:draw_start()
        canvas:round_rect_cw(0,0,18,14,2,2)
        canvas:round_rect_ccw(1.3,1.3,16.7,12.7,1,1)
        canvas:draw_stop()
        rect(a-1,b,7,4,1,c or white)
    elseif s=="sub" then
        text(a,b,"CC",20,c or white,5,"Segoe UI Semibold")
    else
        text(a,b,icons[s],size,c or white,5,font)
    end
end
local marks={}
local function hide_mark(id)
    if marks[id] then command("overlay-remove",id); marks[id]=nil end
end
local function clear_marks() hide_mark(37);hide_mark(38) end
local function mark(a,b,z)
    local id=z>50 and 38 or 37
    local left,top=floor((a-z*.06)*sx),floor((b-z*.06)*sy)
    local size=floor(z*1.12*sx+.5)
    local key=left..":"..top..":"..size
    if marks[id]==key then return end
    mp.command_native({name="overlay-add",id=id,x=left,y=top,file=path("akis.bgra"),
        offset=0,fmt="bgra",w=256,h=256,stride=1024,dw=size,dh=size})
    marks[id]=key
end

local styles = {
    color={{"Gül","FFAEC2"},{"Şeftali","FFC6A4"},{"Buz","9ED9FF"},{"Nane","94E5CD"},{"Leylak","CAB5FF"},{"İnci","FFF3EC"}},
    glass={{"Sıvı cam",8},{"Buzlu",16},{"Mat",0}},
    scale={{"Normal",1},{"Geniş",1.18},{"Kompakt",.86}},
    delay={{"3 sn",3},{"1,5 sn",1.5},{"5 sn",5},{"Sürekli",math.huge}},
    step={{"10 sn",10},{"5 sn",5},{"15 sn",15},{"30 sn",30},{"60 sn",60}},
    remaining={{"Toplam",false},{"Kalan",true}},
    kenar={{"Bulanık","blur"},{"Düz","color"}},
    baslat={{"Tam ekran",true},{"Pencere",false}},
    updates={{"Açık",true},{"Kapalı",false}},
    history={{"Açık",true},{"Kapalı",false}}
}
local prefs=utils.parse_json(read("gorunum.json") or "{}")
if type(prefs)~="table" then prefs={} end
for k,values in pairs(styles) do
    if not values[prefs[k]] then prefs[k]=1 end
end
local function pref(k) return styles[k][prefs[k]][2] end
mp.set_property("border-background",pref("kenar"))
local function persist(k,index)
    prefs[k]=index
    if k=="kenar" then mp.set_property("border-background",pref("kenar")) end
    save("gorunum.json",utils.format_json(prefs))
    accent=pref("color")
    if not pref("history") then recent=nil;save("son.txt","")
    elseif k=="history" and get("path") then
        local p=utils.join_path(get("working-directory",""),get("path"))
        if utils.file_info(p) then recent=p;save("son.txt",p) end
    end
end
accent=pref("color")
if not pref("history") then recent=nil end

local last_shader,menu_height,menu_width
local function lens(visible)
    local opts="akVisible=0"
    local low=native("user-data/akis/etkin")=="akici"
    if visible and pref("glass")>0 and (not low or menu_height>0) and not flag("idle-active") then
        local d=native("osd-dimensions")
        if not d or not d.w or d.w==0 then return end
        local l,r,t,b=d.ml or 0,d.mr or 0,d.mt or 0,d.mb or 0
        opts=fmt("akVisible=1,akW=%d,akH=%d,akLeft=%.2f,akTop=%.2f,akVW=%.2f,akVH=%.2f,akMenu=%d,akPanelW=%d,akBlur=%d,akPanelOnly=%d",
            W,H,l/sx,t/sy,(d.w-l-r)/sx,(d.h-t-b)/sy,menu_height,menu_width,pref("glass"),low and 1 or 0)
    end
    if opts~=last_shader then
        mp.set_property("glsl-shader-opts",opts)
        last_shader=opts
    end
end

local function glass(a,b,w,h,r,panel)
    local alpha=pref("glass")==0 and 0 or (panel and 144 or 96)
    if flag("idle-active") then alpha=min(alpha,100) end
    rect(a,b+4,w,h,r,"030507",199,5)
    rect(a,b,w,h,r,"0D1114",alpha)
    -- A directional hairline follows the contour, keeping the center translucent.
    event(a,b,"F1FAFF",181)
    canvas:draw_start()
    canvas:round_rect_cw(0,0,w,h,r,r)
    canvas:round_rect_ccw(1,1,w-1,h-1,r-1,r-1)
    canvas:draw_stop()
    rect(a+r,b,w-r*2,1,0,"FFFFFF",173)
    rect(a+r,b+h-2,w-r*2,1,0,"D8EAEE",224)
    for i=0,6 do
        local inset=r-math.sqrt(max(0,r*r-(r-2-i*2)^2))+1
        rect(a+inset,b+2+i*2,w-inset*2,2,1,"FFFFFF",238+2*i)
    end
end
local function pearl(a,b,w,h,on)
    rect(a,b+3,w,h,h*.5,"0F060C",160,4)
    rect(a,b,w,h,h*.5,accent)
    rect(a+1,b+1,w-2,h-2,h*.5-1,"FFF3DB",on and 145 or 213)
    rect(a+h*.33,b+1,w-h*.66,1.2,1,"FFF9F3",63)
end

local function inside(a,b,w,h) return x>=a and x<=a+w and y>=b and y<=b+h end
local function add(id,a,b,w,h,action,label)
    local c={id=id,a=a,b=b,w=w,h=h,action=action}
    controls[#controls+1]=c
    if inside(a,b,w,h) then
        if label then hint={a+w/2,b<52 and b+h+23 or b-57,label} end
        return true
    end
end
-- Ask libass for glyph bounds so a Turkish letter never counts as two characters.
-- Measure each string once per size, without drawing another visible layer.
local probe=mp.create_osd_overlay("ass-events")
probe.hidden,probe.compute_bounds=true,true
local widths,width_count={},0
local function measure(s,size)
    local key=size.."|"..s
    if widths[key] then return widths[key] end
    if width_count>=256 then widths,width_count={},0 end
    probe.res_x,probe.res_y=W,H
    probe.data=fmt("{\\pos(0,0)\\an7\\fnSegoe UI\\fs%.1f\\bord0\\shad0\\q2\\b0}",size)..escaped(s)
    local box=probe:update()
    local w=box and box.x1 and math.ceil(box.x1) or #s*size*.48
    widths[key],width_count=w,width_count+1
    return w
end
local function fit(s,size,limit)
    if measure(s,size)<=limit then return s end
    local lo,hi=0,#s
    while lo+1<hi do
        local n=floor((hi+lo)/2)
        if measure(short(s,n),size)<=limit then lo=n else hi=n end
    end
    return short(s,lo)
end
local function hover(a,b,s)
    s=fit(s,17,W-40)
    local w=measure(s,17)+18
    a=clamp(a,w/2+8,W-w/2-8)
    b=clamp(b,18,H-18)
    rect(a-w/2,b-13,w,26,8,"E6F3F9",181)
    rect(a-w/2+1,b-12,w-2,24,7,"080D10",34)
    text(a,b,s,17,white)
end
local function button(id,a,b,s,label,action,sz,selected)
    local over=add(id,a-19,b-19,38,38,action,label)
    if over or selected then rect(a-18,b-18,36,36,18,selected and accent or "FFFFFF",selected and 199 or 220) end
    icon(a,b,s,sz or 20,selected and accent or white)
end
local function message(k,v) command("script-message-to","akis",k,v or "") end
local function speed(n) return fmt("%g",n):gsub("%.",",").."×" end

local focus,band_focus,vol_until=nil,nil,0
local history,page={},1
local function show(k)
    focus,band_focus=nil,nil
    sheet,page,history=k,1,{}
    active=now()
end
local function pick(name)
    return function() if sheet==name then show(nil) else show(name) end end
end
local function deeper(k)
    return function()
        history[#history+1]={sheet,page}
        focus,band_focus=nil,nil
        sheet,page=k,1
    end
end
local function go_back()
    focus,band_focus=nil,nil
    local last=table.remove(history)
    if last then sheet,page=last[1],last[2] else show(nil) end
end
local mini
local function mini_mode()
    if flag("idle-active") then return end
    show(nil)
    if not mini then
        mini={scale=num("current-window-scale",num("window-scale",1)),pin=flag("ontop"),max=flag("window-maximized"),full=flag("fullscreen")}
        mp.set_property_bool("fullscreen",false)
        mp.set_property_bool("window-maximized",false)
        mp.set_property_bool("ontop",true)
        mp.add_timeout(.1,function()
            if mini then mp.set_property_number("current-window-scale",clamp(480/math.max(1,num("dwidth",1280)),.04,2)) end
        end)
    else
        mp.set_property_number("current-window-scale",mini.scale)
        mp.set_property_bool("ontop",mini.pin)
        mp.set_property_bool("window-maximized",mini.max)
        mp.set_property_bool("fullscreen",mini.full)
        mini=nil
    end
end
mp.register_script_message("mini",mini_mode)
mp.register_script_message("skip",function(dir)
    command("seek",pref("step")*tonumber(dir),"relative+keyframes")
end)

-- Keep window commands within reach at the physical top and right edges.
local function tool(id,a,s,label,fn,selected)
    local u=toolbar
    local b,w,h=17*u,36*u,34*u
    local over=add(id,a-w/2,0,w+(id=="close" and 2*u or 0),h,fn)
    if over or selected then
        rect(a-w/2+u,u,w-2*u,h-2*u,5*u,id=="close" and "C42B3A" or white,id=="close" and 0 or 218)
        if over and label then hint={a,h+20,label} end
    end
    local size=({close=11,max=11,min=11,marks=13,queue=14,open=15,pin=13})[id] or 14
    icon(a,b,s,size*u,selected and accent or white)
end
local function restore_or_maximize()
    if flag("fullscreen") then
        mp.set_property_bool("fullscreen",false)
        mp.set_property_bool("window-maximized",false)
    else
        command("cycle","window-maximized")
    end
end
local function frame_buttons()
    local u=toolbar
    tool("min",W-92*u,"mini","Küçült",function() mp.set_property_bool("window-minimized",true) end)
    local big=flag("fullscreen") or flag("window-maximized")
    tool("max",W-56*u,big and "restore" or "max",big and "Geri yükle" or "Büyüt",restore_or_maximize)
    tool("close",W-20*u,"close","Kapat",function() command("quit") end)
end

local backdrop
local function silk()
    local key=W.."/"..H..accent
    if backdrop and backdrop.key==key then canvas:append(backdrop.ass);return end
    local before=canvas
    canvas=assdraw.ass_new()
    rect(0,0,W,H,0,"0A0D10")
    for i=0,63 do
        local y=floor(H*i/64)
        rect(0,y,W,floor(H*(i+1)/64)-y,0,"42505B",197+floor(58*math.sin(i/64*1.57)))
    end
    -- Fine ribbons along the two edges leave a quiet area for the main action.
    for i=1,48 do
        local f=i/48
        event(0,0,i<39 and accent or "FFB387",floor(249-44*f^3))
        canvas:draw_start()
        canvas:move_to(0,H*(.22+.34*f))
        canvas:bezier_curve(W*.22,H*(.33+.2*f),W*.12,H*(.84-.27*f),W*.46,H*(.78+.22*f))
        canvas:bezier_curve(W*.118,H*(.84-.27*f),W*.22,H*(.33+.20*f)+1,0,H*(.22+.34*f)+1)
        canvas:draw_stop()
        event(0,0,accent,floor(250-40*f^3))
        canvas:draw_start()
        canvas:move_to(W,H*(.26+.34*f))
        canvas:bezier_curve(W*.78,H*(.55-.34*f),W*.86,H*(.76+.18*f),W*.58,H*(.79+.32*f))
        canvas:bezier_curve(W*.861,H*(.76+.18*f),W*.78,H*(.55-.34*f)+1,W,H*(.26+.34*f)+1)
        canvas:draw_stop()
    end
    backdrop={ass=canvas.text,key=key}
    canvas=before
    canvas:append(backdrop.ass)
end
local wake,refresh
local function sharing() return win and win.mcp and win.mcp.active() end
local function share_video()
    mp.osd_message(win and win.mcp and win.mcp.toggle() or "MCP kullanılamıyor",3)
    wake()
end
mp.register_script_message("mcp",share_video)
local function audio_sharing() return sharing() and win.mcp.audio_active() end
local function share_audio()
    mp.osd_message(sharing() and win.mcp.toggle_audio() or "Önce bu videoyu paylaş",3)
    wake()
end
mp.register_script_message("mcp-audio",share_audio)
-- The check runs outside mpv and never touches the playing file.
local update={version="0.10.0",state="idle"}
local function poll_update(manual)
    if update.busy or (not manual and not pref("updates")) then return end
    update.busy=true
    update.state="checking"
    refresh()
    mp.command_native_async({name="subprocess",args={path("../Akis.Update.exe"),"--check"},
        playback_only=false,capture_stdout=true},function(ok,result)
        update.busy=false
        local s=ok and result and result.status==0 and (result.stdout or ""):match("^%s*(%S+)%s*$") or ""
        if not manual and not pref("updates") then update.state="idle"; return end
        if s:match("^%d+%.%d+%.%d+$") then
            update.available=s
            update.state="available"
        elseif s=="current" then
            update.state="current"
            update.available=nil
        else
            update.state="error"
        end
        if manual or update.available then wake() else refresh() end
    end)
end
local function install_update()
    if update.busy or not update.available then return end
    local pid=get("pid")
    if not pid then update.state="failed";return end
    update.busy=true
    update.state="installing"
    wake()
    local resume=pref("history") and not flag("idle-active") and get("path") and "1" or "0"
    mp.command_native_async({name="subprocess",args={path("../Akis.Update.exe"),"--install",
        update.available,pid,resume},playback_only=false,capture_stdout=true},function(ok,result)
        local s=ok and result and (result.stdout or ""):match("^%s*(%S+)%s*$") or ""
        if s=="ready" and result.status==0 then
            if not flag("idle-active") and get("path") then command("quit-watch-later")
            else command("quit") end
            return
        end
        update.busy=false
        update.state=s=="busy" and "busy" or "failed"
        mp.osd_message(s=="busy" and "Diğer Akış penceresini kapat" or "Güncelleme yapılamadı. Tekrar dene.",4)
        wake()
    end)
end
local function update_banner(u)
    if not update.available or sheet or W<495*u then return end
    local busy=update.state=="installing"
    local caption=busy and "İndiriliyor…" or ("Güncelle  ·  "..update.available)
    local a,b,w,h=114*u,5*u,143*u,24*u
    local over=add("new-release",a,b,w,h,install_update,busy and "Dosya doğrulanınca Akış yeniden açılır" or "Güncelle ve yeniden aç")
    rect(a,b,w,h,12*u,accent,over and 0 or 18)
    text(a+w/2,b+h/2,caption,14*u,ink,5,"Segoe UI Semibold")
end
local function home()
    local cx,cy=sheet and W<1010 and (W-312)/2 or W/2,H*.45 - max(0,500-H)*.2
    silk()
    local u=toolbar
    mark(13*u,7*u,20*u);text(41*u,17*u,"Akış",17*u,white,4,"Segoe UI Semibold")
    frame_buttons()
    update_banner(u)
    tool("look",W-134*u,"gear","Görünüm",pick("look"),sheet=="look")
    mark(cx-46,cy-129,92)
    text(cx,cy+1,"Akış",48,white,5,"Segoe UI Semibold")
    text(cx,cy+47,"Bir video seç veya dosyayı buraya bırak",21,gray)
    local over=add("ac",cx-87,cy+81,174,48,function() message("ac") end)
    pearl(cx-87,cy+81,174,48,over)
    icon(cx-50,cy+105,"folder",21,ink)
    text(cx+15,cy+104,"Video aç",21,ink,5,"Segoe UI Semibold")
    if recent and H>=440 then
        local w=min((sheet and W<1010 and W-364 or W-72),600)
        local a,b=cx-w/2,H-105
        local on=add("son",a,b,w,72,function()
            if utils.file_info(recent) then command("loadfile",recent,"replace")
            else recent=nil; save("son.txt",""); mp.osd_message("Video taşınmış veya silinmiş") end
        end)
        glass(a,b,w,72,22,false)
        if on then rect(a,b,w,72,22,accent,231) end
        rect(a+16,b+14,44,44,22,accent,211);icon(a+38,b+36,"play",20,accent)
        text(a+78,b+22,"Son izlenen",16,accent,4,"Segoe UI Semibold")
        text(a+78,b+46,short(title(recent),floor((w-150)/10)),20,white,4)
        icon(a+w-30,b+36,"chev",17,gray)
    end
end

local function home_screen()
    show(nil)
    if flag("idle-active") then return end
    if mini then mini_mode() end
    if num("time-pos",0)>1 then command("write-watch-later-config") end
    mp.set_property_bool("fullscreen",false)
    command("stop")
end
mp.register_script_message("home",home_screen)
local function snapshot()
    if flag("idle-active") then return end
    show(nil)
    mp.command_native_async({"screenshot","video"},function(ok)
        mp.osd_message(ok and "Kare kaydedildi   ·   Kareler" or "Kare kaydedilemedi")
    end)
end
mp.register_script_message("snapshot",snapshot)

-- Named points belong to the opened file. They do not modify its chapters.
local marks_data,file_key={},nil
local function file_marks()
    local path=get("path")
    if not path or path:find("://",1,true) then return nil end
    return utils.join_path(get("working-directory",""),path)
end
local function load_points()
    file_key=file_marks()
    marks_data={}
    if not file_key then return end
    local data=utils.parse_json(read("yer-imleri.json") or "{}")
    if type(data)=="table" and type(data[file_key])=="table" then
        for _,m in ipairs(data[file_key]) do
            if type(m)=="table" and type(m.t)=="number" and type(m.name)=="string" then
                marks_data[#marks_data+1]=m
            end
        end
    end
end
local function save_points()
    if not file_key then return end
    local all=utils.parse_json(read("yer-imleri.json") or "{}")
    if type(all)~="table" then return end
    table.sort(marks_data,function(a,b) return a.t<b.t end)
    if next(all)==nil then all={} end
    all[file_key]=#marks_data>0 and marks_data or nil
    save("yer-imleri.json",next(all) and utils.format_json(all) or "{}")
end
local function add_point()
    local t=num("time-pos")
    if not t or not file_key then return end
    for _,p in ipairs(marks_data) do
        if math.abs(p.t-t)<.05 then mp.osd_message("Bu kare zaten işaretli");return end
    end
    marks_data[#marks_data+1]={t=t,name="İşaret  ·  "..clock(t)}
    save_points()
    active=now()
    mp.osd_message("Yer imi eklendi   ·   "..clock(t))
end
local function name_point(m)
    show(nil)
    local key=file_key
    require("mp.input").get({prompt="Yer imi adı   ",default_text=m.name,submit=function(v)
        if file_key~=key or not v:find("%S") then return end
        m.name=short(v:gsub("[\r\n]"," "),48)
        save_points()
        show("marks")
    end})
end
mp.register_script_message("add-mark",add_point)
local function header()
    local u=toolbar
    for i=0,13 do rect(0,i*4*u,W,4*u,0,"09080D",math.floor(52+14*i)) end
    frame_buttons()
    tool("back-home",19*u,"homeback","Ana ekran",home_screen)
    mark(43*u,7*u,20*u)
    text(70*u,17*u,"Akış",17*u,white,4,"Segoe UI Semibold")
    if sharing() then
        local over=add("share-stop",114*u,5*u,80*u,24*u,share_video,"Paylaşımı durdur  ·  Ctrl+Alt+M")
        rect(114*u,5*u,80*u,24*u,12*u,accent,over and 0 or 18)
        text(154*u,17*u,audio_sharing() and "MCP + ses" or "MCP açık",14*u,ink,5,"Segoe UI Semibold")
    else
        update_banner(u)
    end
    local xr=W-134*u
    tool("open",xr,"folder","Video aç",function()message("ac")end)
    tool("pin",xr-36*u,"pin","Üstte tut",function() command("cycle","ontop") end,flag("ontop"))
    tool("queue",xr-72*u,"list","Oynatma listesi",pick("queue"),sheet=="queue")
    tool("marks",xr-108*u,"bookmark","Yer imleri",pick("marks"),sheet=="marks")
end
local function timeline(t,d)
    local inset=d>=3600 and 89 or 73
    local a,b,w=inset,H-77,W-inset*2
    local fraction=clamp(t/max(d,.01),0,1)
    if drag and drag.id=="seek" then fraction=drag.fraction or fraction end
    local on=add("seek",a,b-14,w,28,nil)
    local r=(on or (drag and drag.id=="seek")) and 2.7 or 1.8
    rect(a,b-r,w,r*2,r,"FFFFFF",151)
    local buffered=num("demuxer-cache-duration",0)/max(.01,d)
    rect(a,b-r,w*min(1,fraction+buffered),r*2,r,"FFFFFF",117)
    rect(a,b-r,w*fraction,r*2,r,accent)
    if d>0 then
        for _,chapter in ipairs(native("chapter-list") or {}) do
            local xp=a+clamp(chapter.time/d,0,1)*w
            rect(xp-1,b-3,2,6,1,"16131C")
            if inside(xp-4,b-10,8,20) then hint={xp,b-33,clock(chapter.time).."  "..short(chapter.title or "Bölüm",32)} end
        end
        for _,m in ipairs(marks_data) do
            local xm=a+clamp(m.t/d,0,1)*w
            rect(xm-1.5,b-5,3,10,1,white)
            if inside(xm-5,b-11,10,22) then hint={xm,b-33,m.name} end
        end
        for _,k in ipairs({"ab-loop-a","ab-loop-b"}) do
            local s=num(k)
            if s and s>=0 then rect(a+clamp(s/d,0,1)*w-2,b-7,4,14,2,"FFD39A") end
        end
    end
    local xx=a+w*fraction
    rect(xx-9,b-9,18,18,9,"211A23",80)
    rect(xx-5,b-5,10,10,5,accent)
    if not hint and (on or (drag and drag.id=="seek")) then
        local p=clamp((x-a)/w,0,1)
        hint={a+w*p,b-33,clock(p*d)}
    end
    text(a-14,b,clock(fraction*d),16,white,6,"Segoe UI Semibold")
    local rem=pref("remaining")
    text(a+w+14,b,rem and "−"..clock(d-t) or clock(d),16,white,4,"Segoe UI Semibold")
    add("duration",a+w+4,b-13,inset-4,26,function() persist("remaining",3-prefs.remaining) end)
end

local function volume_delta(amount)
    vol_until=now()+1.25
    local v=clamp(num("volume",100)+tonumber(amount),0,100)
    mp.set_property_number("volume",v)
    if v>0 and flag("mute") then mp.set_property_bool("mute",false) end
    active=now()
end
mp.register_script_message("volume",volume_delta)
local function toggle_mute()
    vol_until=now()+1.25
    if num("volume",100)==0 then volume_delta(25)
    else mp.set_property_bool("mute",not flag("mute")) end
end
mp.register_script_message("mute",toggle_mute)

local function strip()
    local opaque=pref("glass")==0
    local light=native("user-data/akis/etkin")=="akici"
    rect(0,H-94,W,94,0,"090D10",opaque and 0 or (light and 76 or 106))
    rect(0,H-94,W,1,0,"FFF0E9",239)
    if not opaque then
        for i=0,11 do rect(0,H-60+i*5,W,5,0,"090C0E",253-i*5) end
    end
end
local function play_control(cx,cy)
    local paused=flag("pause")
    local over=add("play",cx-26,cy-26,52,52,function() command("cycle","pause") end,paused and "Oynat" or "Duraklat")
    local r=over and 23 or 21
    rect(cx-r,cy-r,r*2,r*2,r,accent)
    rect(cx-r+1,cy-r+1,r*2-2,r*2-2,r-1,"FFE4CC",150)
    rect(cx-r+3,cy-r+3,r*2-6,r*2-6,r-3,over and "543944" or "282329")
    if paused then
        event(cx-6,cy-9,white)
        canvas:draw_start()
        canvas:move_to(0,1)
        canvas:bezier_curve(0,0,1,-.3,2,.3)
        canvas:line_to(14,7.7)
        canvas:bezier_curve(16,8.9,16,9.4,14,10.4)
        canvas:line_to(2,17.6)
        canvas:bezier_curve(.6,18.3,0,17.8,0,17)
        canvas:draw_stop()
    else
        rect(cx-7,cy-8,5,16,2,white)
        rect(cx+2,cy-8,5,16,2,white)
    end
end
local function cycle_repeat()
    if get("loop-file")~="no" then
        mp.set_property("loop-file","no")
        mp.set_property("loop-playlist","no")
    elseif get("loop-playlist")~="no" then
        mp.set_property("loop-playlist","no")
        mp.set_property("loop-file","inf")
    elseif num("playlist-count",0)>1 then
        mp.set_property("loop-playlist","inf")
    else mp.set_property("loop-file","inf") end
end
local function transport()
    local cx,b=W/2,H-35
    local wide=W>=1150
    local many=num("playlist-count",0)>1
    local space=wide and 45 or 42
    local vol=num("volume",100)
    local muted=flag("mute") or vol==0
    local filename=title(get("filename",""))
    local room=cx-(wide and 197 or 137)
    local info=add("media",15,b-20,room,40,pick("media"),"Medya bilgileri")
    text(19,b,fit(filename,19,room*.93),19,info and accent or white,4,"Segoe UI Semibold")
    play_control(cx,b)
    button("back",cx-49,b,"back","10 sn geri",function() command("seek",-10,"relative+keyframes") end,21)
    button("next",cx+49,b,"fwd","30 sn ileri",function() command("seek",30,"relative+keyframes") end,21)
    button("prev",cx-49-space,b,"prev",many and "Önceki video" or "Önceki kare",function()
        if many then command("playlist-prev","weak") else command("frame-back-step") end
    end,15)
    button("forward",cx+49+space,b,"next",many and "Sonraki video" or "Sonraki kare",function()
        if many then command("playlist-next","weak") else command("frame-step") end
    end,15)
    if wide then
        if many then
            button("shuffle",cx-49-2*space,b,"shuffle","Listeyi karıştır",function()command("playlist-shuffle")end,16)
        else
            button("mark",cx-49-2*space,b,"bookmark","Yer imi ekle  ·  Ctrl+B",add_point,17)
        end
        local one=get("loop-file")~="no"
        local loop=one or get("loop-playlist")~="no"
        button("repeat",cx+49+2*space,b,one and "one" or "loop",
            one and "Tekrarı kapat" or (loop and "Videoyu tekrarla" or "Tekrarla"),cycle_repeat,17,loop)
    end
    -- Keep the scrubber and volume independent, even when a menu is open.
    local full=flag("fullscreen")
    local right=W-24
    button("more",right,b,"more","Ayarlar",pick("settings"),17,sheet=="settings")
    right=right-42
    button("full",right,b,full and "exit" or "full","Tam ekran  ·  F",function() command("cycle","fullscreen") end,17)
    if W>=1020 or mini then
        right=right-42
        button("mini",right,b,"miniwin",mini and "Normal pencere" or "Mini oynatıcı",mini_mode,16,mini~=nil)
    end
    local label=W>=1270
    local width=clamp(math.floor((W-620)*.19),68,130)
    local edge=right-32
    local from=edge-width-(label and 48 or 0)
    local speaker=from-27
    local part=clamp(vol/100,0,1)
    local hot=add("volume",from,b-17,width,34,nil)
    local editing=hot or (drag and drag.id=="volume")
    local glyph=muted and "mute" or (vol<34 and "low" or (vol<67 and "mid" or "sound"))
    button("mute",speaker,b,glyph,nil,toggle_mute,19)
    local rad=editing and 6 or 4.5
    local knob=from+part*width
    rect(from,b-2,width,4,2,white,173)
    rect(from,b-2,part*width,4,2,muted and gray or accent,muted and 93 or 0)
    rect(knob-rad-1,b-rad,rad*2+2,rad*2+2,rad+1,"140C13",161)
    rect(knob-rad,b-rad,rad*2,rad*2,rad,muted and gray or white)
    local pct="%"..math.floor(vol+.5)
    if label then text(edge,b,pct,16,muted and gray or white,6,"Segoe UI Semibold")
    elseif editing or now()<vol_until then hint={knob,H-114,muted and "Sessiz" or pct} end
    local limit=cx+(wide and 167 or 119)
    local tracks=speaker-42
    if tracks-19>=limit then
        button("tracks",tracks,b,"sub","Ses ve altyazı",pick("tracks"),17,sheet=="tracks")
        local rate=tracks-51
        if rate-29>=limit then
            local on=add("speed",rate-29,b-19,58,38,pick("speed"),"Oynatma hızı")
            if on or sheet=="speed" then rect(rate-28,b-16,56,32,16,accent,210) end
            text(rate,b,speed(num("speed",1)),18,sheet=="speed" and accent or white,5,"Segoe UI Semibold")
        end
    end
end

local tonality={
    {"Düz"},
    {"Konuşma","volume=-3dB,equalizer=f=180:t=o:w=1.5:g=-3,equalizer=f=2400:t=o:w=2:g=3"},
    {"Bas","volume=-4dB,equalizer=f=94:t=o:w=1.8:g=4"},
    {"Parlak","volume=-3dB,equalizer=f=5000:t=o:w=2:g=3"},
    {"Gece","acompressor=threshold=0.12:ratio=4:attack=12:release=300:makeup=1.3,alimiter=limit=0.95:level=0"}
}
local tone=1
local bands={60,170,310,600,1000,3000,6000,12000,14000,16000}
local gains={0,0,0,0,0,0,0,0,0,0}
local function equalize()
    if tone~=1 then command("af","remove","@akis_ton");tone=1 end
    local parts,headroom={},0
    for i,v in ipairs(gains) do
        if v~=0 then
            headroom=max(headroom,v)
            parts[#parts+1]=fmt("equalizer=f=%d:t=q:w=1.5:g=%d",bands[i],v)
        end
    end
    if #parts==0 then return end
    local graph="volume=-"..headroom.."dB,"..table.concat(parts,",")
    if command("af","add","@akis_ton:lavfi=["..graph.."]") then tone=6
    else mp.osd_message("Ekolayzer uygulanamadı") end
end
local function reset_eq()
    for i in ipairs(gains) do gains[i]=0 end
    equalize()
end

local function set_tone(i)
    if tone==i then return end
    if tone~=1 then command("af","remove","@akis_ton") end
    tone=1
    for n in ipairs(gains) do gains[n]=0 end
    if i==1 or command("af","add","@akis_ton:lavfi=["..tonality[i][2].."]") then
        tone=i
    else
        mp.osd_message("Ses profili uygulanamadı")
    end
end
local headings={
    updates="Güncellemeler",mcp="Yapay zekâ · MCP",
    tone="Ses profili",settings="Ayarlar",eq="Ekolayzer",marks="Yer imleri",chapters="Bölümler",media="Medya bilgileri",speed="Oynatma hızı",mod="Görüntü profili",cozum="Video çözme",
    bellek="Ön bellek",tracks="Ses ve altyazı",look="Görünüm",color="Vurgu rengi",
    glass="Panel dokusu",scale="Arayüz boyutu",delay="Denetimleri gizle",
    step="Ok tuşlarıyla sarma",video="Görüntü",picture="Renk ve ışık",
    subs="Altyazı",sound="Ses",audio="Ses parçası",sub="Altyazı seç",device="Ses çıkışı",
    queue="Oynatma listesi",playback="Oynatma",size="Kadraj",engine="Performans",textcolor="Altyazı rengi"
}
local options={
    mod={{"otomatik","Otomatik"},{"akici","Akıcı"},{"kaliteli","Kaliteli"}},
    cozum={{"auto","Otomatik"},{"d3d11va","D3D11VA"},{"no","İşlemci"}},
    bellek={{"auto","Otomatik"},{"10","10 saniye"},{"45","45 saniye"},{"90","90 saniye"}}
}
local function setting(k) return native("user-data/akis/"..k) end
local function current(k)
    for _,v in ipairs(options[k]) do if v[1]==setting(k) then return v[2] end end
    return "Otomatik"
end
local function rows_for(name)
    local rows={}
    local function row(label,value,fn,ico,checked)
        local r={label=label,value=value or "",fn=fn,ico=ico,checked=checked}
        rows[#rows+1]=r
        return r
    end
    local function nav(k,ico,v,label)
        local r=row(label or headings[k],v,deeper(k),ico)
        r.nav=true
        return r
    end
    local function toggle(label,on,fn)
        row(label,nil,fn).switch=on and 1 or 0
    end
    local function switch(label,k)
        toggle(label,flag(k),function() command("cycle",k) end)
    end
    local function once(fn) return function() show(nil);fn() end end
    local function step(label,k,low,high,by,unit)
        local v=num(k,0)
        local r=row(label,fmt("%g",v):gsub("%.",",")..(unit or ""))
        r.step=function(sign)
            local n=clamp(v+sign*by,low,high)
            mp.set_property_number(k,math.floor(n*100+.5)/100)
        end
    end
    local function reset(values)
        row("Sıfırla",nil,function()
            for k,v in pairs(values) do mp.set_property_number(k,v) end
        end,"reset")
    end
    local function prefrow(k,ico)
        local r=nav(k,ico,styles[k][prefs[k]][1])
        if k=="color" then r.swatch=accent end
    end
    if name=="settings" then
        nav("updates","reset",update.available or update.version)
        nav("playback","play")
        nav("marks","bookmark",tostring(#marks_data))
        nav("queue","list",tostring(num("playlist-count",0)))
        nav("video","video")
        nav("sound","sound")
        nav("subs","sub")
        nav("engine","perf",current("mod"))
        nav("look","brush")
        nav("media","info")
        nav("mcp","chip",sharing() and "Açık" or "Kapalı")
        row("Videoları Akış’la aç",nil,once(function()
            command("script-message-to","osc","varsayilan")
        end),"gear")
    elseif name=="mcp" then
        toggle("Bu videoyu paylaş",sharing(),share_video)
        toggle("Ses analizine izin ver",audio_sharing(),share_audio)
        row("Kareler ve altyazılar paylaşılır.")
        row("Ses izniyle konuşmalar ve")
        row("ortam sesleri de incelenir.")
        row("Son karede paylaşım sürer.")
        row("Video değişince kapanır.")
        row("Kısayol","Ctrl+Alt+M")
    elseif name=="updates" then
        row("Yüklü sürüm",update.version)
        if update.available then
            row(update.state=="installing" and "İndiriliyor…" or "Güncelle ve yeniden aç",update.available,install_update)
        end
        local label=({checking="Kontrol ediliyor…",current="Güncel · Yeniden denetle",
            installing="Doğrulamadan sonra yeniden açılır",error="Bağlanılamadı · Tekrar dene",
            failed="Güncelleme başarısız · Denetle",busy="Diğer pencereleri kapat"})[update.state]
        row(label or "Güncellemeleri denetle",nil,function()poll_update(true)end,"reset")
        toggle("Otomatik denetle",pref("updates"),function()
            persist("updates",3-prefs.updates)
            if pref("updates") then poll_update(false) end
        end)
    elseif name=="marks" then
        row("Yer imi ekle","Ctrl + B",add_point,"bookmark")
        if num("chapters",0)>0 then nav("chapters","list",tostring(num("chapters",0))) end
        for i,m in ipairs(marks_data) do
            local label=m.name:match("^İşaret  ·  ") and m.name or (clock(m.t).."   "..m.name)
            local r=row(label,"",once(function()command("seek",m.t,"absolute+exact")end),"play")
            r.point=m
            r.remove=function() table.remove(marks_data,i);save_points() end
        end
    elseif name=="chapters" then
        for i,v in ipairs(native("chapter-list") or {}) do
            row(v.title or ("Bölüm "..i),clock(v.time),once(function()
                command("seek",v.time,"absolute+exact")
            end),nil,num("chapter",-1)==i-1)
        end
    elseif name=="media" then
        local dec=get("hwdec-current","no")
        local sz=num("file-size",0)
        row("Çözünürlük",fmt("%d × %d",num("width",0),num("height",0)))
        row("Kaynak",fmt("%.2f FPS",num("container-fps",0)))
        row("Kapsayıcı",get("file-format","–"):upper())
        row("Video",get("video-format","–"):upper())
        row("Çözücü",dec=="no" and "İşlemci" or dec:upper())
        row("Ses",get("audio-codec-name","–"):upper())
        row("Dosya boyutu",sz>1e9 and fmt("%.2f GB",sz/1e9) or fmt("%.1f MB",sz/1e6))
        row("Kareyi kaydet","Ctrl + S",snapshot,"capture")

    elseif name=="engine" then
        nav("mod","video",current("mod"))
        nav("cozum","chip",current("cozum"))
        nav("bellek","buffer",current("bellek"))
        toggle("FPS ve kare kaybı",setting("panel"),function() message("panel") end)
        row("Ayrıntılı istatistikler","Shift + I",once(function() command("script-binding","stats/display-stats-toggle") end),"info")
    elseif name=="look" then
        nav("updates","reset",update.available or update.version)
        prefrow("color","brush")
        prefrow("glass","layers")
        prefrow("scale","size")
        prefrow("delay","timer")
        toggle("Tam ekranda aç",pref("baslat"),function()persist("baslat",3-prefs.baslat) end)
        toggle("Kalan süreyi göster",pref("remaining"),function() persist("remaining",3-prefs.remaining) end)
        toggle("Son izleneni hatırla",pref("history"),function() persist("history",3-prefs.history) end)
        row("Görünümü sıfırla",nil,function()
            for _,key in ipairs({"color","glass","scale","delay","remaining"}) do prefs[key]=1 end
            persist("color",1)
        end,"reset")
    elseif styles[name] then
        for i,v in ipairs(styles[name]) do
            local r=row(v[1],nil,function() persist(name,i);go_back() end,nil,prefs[name]==i)
            if name=="color" then r.swatch=v[2] end
        end
    elseif name=="playback" then
        nav("speed","speed",speed(num("speed",1)))
        nav("marks","bookmark")
        prefrow("step","fwd")
        row("Zamana git","Ctrl + G",once(function() message("git") end),"timer")
        row("Son atlamayı geri al","Ctrl + Z",once(function() command("revert-seek") end),"reset")
        toggle("Videoyu tekrarla",get("loop-file")~="no",function() command("cycle-values","loop-file","inf","no") end)
        row("A–B döngüsü","Ctrl + L",once(function() command("ab-loop") end),"loop")
        row(mini and "Normal pencere" or "Mini oynatıcı","Ctrl + M",mini_mode,"miniwin")
    elseif name=="video" then
        row("Kareyi kaydet","Ctrl + S",snapshot,"capture")
        nav("picture","brush")
        nav("size","size")
        toggle("Kenarları bulanıklaştır",pref("kenar")=="blur",function()persist("kenar",3-prefs.kenar) end)
        step("Yakınlaştır","video-zoom",-.5,3,.1)
        row("Sağa döndür",get("video-rotate","0").."°",function()
            mp.set_property_number("video-rotate",(num("video-rotate",0)+90)%360)
        end,"rotate")
        nav("mod","video",current("mod"))
        reset({["video-zoom"]=0,["video-rotate"]=0,["video-aspect-override"]=-1,panscan=0})
    elseif name=="size" then
        for _,v in ipairs({{"Sığdır",-1,0},{"Doldur",-1,1},{"16 ∶ 9",16/9,0},{"4 ∶ 3",4/3,0},{"21 ∶ 9",21/9,0}}) do
            local ratio=num("video-aspect-override",-1)
            row(v[1],nil,function()
                mp.set_property_number("panscan",v[3])
                mp.set_property_number("video-aspect-override",v[2])
                mp.set_property_number("video-zoom",0)
                go_back()
            end,nil,math.abs((ratio<0 and -1 or ratio)-v[2])<.003 and num("panscan",0)==v[3])
        end
    elseif name=="picture" then
        step("Parlaklık","brightness",-100,100,5)
        step("Kontrast","contrast",-100,100,5)
        step("Doygunluk","saturation",-100,100,5)
        step("Gama","gamma",-100,100,5)
        step("Renk tonu","hue",-100,100,5)
        reset({brightness=0,contrast=0,saturation=0,gamma=0,hue=0})

    elseif name=="tracks" then
        nav("subs","sub")
        nav("sound","sound")
        row("Altyazı yükle","Ctrl + J",once(function() message("ac","altyazi") end),"folder")
        step("Ses gecikmesi","audio-delay",-15,15,.1," sn")
        step("Altyazı gecikmesi","sub-delay",-60,60,.1," sn")
    elseif name=="tone" then
        for i,v in ipairs(tonality) do
            row(v[1],nil,function() set_tone(i);go_back() end,nil,tone==i)
        end
    elseif name=="sound" then
        nav("tone","music",tonality[tone] and tonality[tone][1] or "Özel")
        nav("eq","buffer","10 bant")
        nav("audio","sound")
        nav("device","headset")
        step("Ses gecikmesi","audio-delay",-15,15,.1," sn")
        switch("Hız değişince tonu koru","audio-pitch-correction")
        row("Sıfırla",nil,function()
            mp.set_property_number("audio-delay",0)
            mp.set_property_bool("audio-pitch-correction",true)
            set_tone(1)
        end,"reset")
    elseif name=="subs" then
        nav("sub","sub")
        row("Altyazı yükle","Ctrl + J",once(function() message("ac","altyazi") end),"folder")
        switch("Altyazıyı göster","sub-visibility")
        step("Boyut","sub-scale",.5,3,.1,"×")
        step("Dikey konum","sub-pos",0,110,5,"%")
        step("Gecikme","sub-delay",-60,60,.1," sn")
        nav("textcolor","brush")
        row("Sıfırla",nil,function()
            mp.set_property_number("sub-pos",100)
            mp.set_property_number("sub-scale",1)
            mp.set_property_number("sub-delay",0)
            mp.set_property("sub-color","#FFFFFF")
            mp.set_property_bool("sub-visibility",true)
        end,"reset")
    elseif name=="textcolor" then
        for _,v in ipairs({{"Beyaz","FFFFFF"},{"Krem","FFEFD5"},{"Sarı","FFE066"},{"Pembe","FFB1C6"}}) do
            local r=row(v[1],nil,function() mp.set_property("sub-color","#"..v[2]);go_back() end)
            r.swatch=v[2]
        end
    elseif name=="device" then
        for _,v in ipairs(native("audio-device-list") or {}) do
            row(v.name=="auto" and "Otomatik" or v.description,nil,function()
                mp.set_property("audio-device",v.name);go_back()
            end,nil,v.name==get("audio-device"))
        end
    elseif name=="audio" or name=="sub" then
        local key=name=="audio" and "aid" or "sid"
        row("Kapalı",nil,function() mp.set_property(key,"no");go_back() end,nil,get(key)=="no")
        for _,v in ipairs(native("track-list") or {}) do
            if v.type==name then
                local label=v.title or v.lang or ((name=="audio" and "Ses " or "Altyazı ")..v.id)
                row(label,v.codec or "",function()
                    mp.set_property_number(key,v.id)
                    if name=="sub" then mp.set_property_bool("sub-visibility",true) end
                    go_back()
                end,nil,v.selected)
            end
        end
    elseif name=="queue" then
        row("Video ekle","Ctrl + E",once(function() message("ac","ekle") end),"folder")
        toggle("Listeyi tekrarla",get("loop-playlist")~="no",function()
            command("cycle-values","loop-playlist","inf","no")
        end)
        if num("playlist-count",0)>1 then
            row("Karıştır",nil,function() command("playlist-shuffle") end,"shuffle")
        end
        for i,v in ipairs(native("playlist") or {}) do
            row(title(v.filename),nil,once(function()
                if v.current then return end
                if num("time-pos",0)>1 then command("write-watch-later-config") end
                command("playlist-play-index",i-1)
            end),nil,v.current)
        end
    elseif options[name] then
        for _,v in ipairs(options[name]) do
            row(v[2],nil,function() message(name,v[1]);go_back() end,nil,v[1]==setting(name))
        end
    end
    return rows
end

local function sliders(name,a,b)
    local mid=a+menu_width/2
    if name=="speed" then
        local v=num("speed",1)
        local function set(n) mp.set_property_number("speed",clamp(n,.25,4)) end
        text(a+menu_width-47,b+21,speed(v),19,accent,6,"Segoe UI Semibold")
        local cy=b+61
        for _,sign in ipairs({-1,1}) do
            local x0=mid+sign*(menu_width/2-26)
            local over=add("step"..sign,x0-16,cy-16,32,32,function()set(floor(v*20+.5+sign)/20)end)
            rect(x0-13,cy-13,26,26,13,"FFFFFF",over and 190 or 226)
            rect(x0-5,cy-.8,10,1.6,.8,white)
            if sign==1 then rect(x0-.8,cy-5,1.6,10,.8,white) end
        end
        local dx,span=a+52,menu_width-104
        local on=add("rate",dx,cy-15,span,30,nil)
        local f=clamp((v-.25)/3.75,0,1)
        rect(dx,cy-1.7,span,3.4,1.7,"FFFFFF",169)
        rect(dx,cy-1.7,span*f,3.4,1.7,accent)
        rect(dx+span*.2-.7,cy+6,1.4,4,.7,white,83)
        local r=(on or (drag and drag.id=="rate")) and 6 or 5
        rect(dx+span*f-r,cy-r,r*2,r*2,r,white)
        local step=(menu_width-20)/5
        rect(a+10,b+84,menu_width-20,62,11,"080C0F",203)
        rect(a+19,b+114.5,menu_width-38,1,0,"FFFFFF",229)
        for i,n in ipairs({.25,.5,.75,1,1.25,1.5,1.75,2,3,4}) do
            local ax,ay=a+10+((i-1)%5)*step,b+84+floor((i-1)/5)*31
            local sel=math.abs(v-n)<.01
            local over=add("preset"..i,ax,ay,step,31,function()set(n);go_back()end)
            if over or sel then rect(ax+2,ay+2,step-4,27,9,sel and accent or "FFFFFF",sel and 0 or 215) end
            text(ax+step/2,ay+15.5,speed(n),17,sel and ink or white,5,"Segoe UI Semibold")
        end
    elseif name=="eq" then
        local off=tonality[tone] and tone~=1 and not (drag and drag.id=="band")
        text(a+20,b+76,off and "Özel ayar ses profilini değiştirir" or "Ses kazancı   ·   dB",16,gray,4)
        for i,hz in ipairs(bands) do
            local x0=a+22+(i-1)*28
            local value=off and 0 or gains[i]
            text(x0,b+104,tostring(value),15,accent)
            local hit=add("band",x0-14,b+124,28,116,nil)
            controls[#controls].band=i
            local dy=value*5.8
            rect(x0-1.5,b+124,3,116,1.5,line)
            rect(x0-1.5,b+182-max(dy,0),3,math.abs(dy),1.5,accent)
            rect(x0-4,b+182,8,1,0,gray)
            local r=(hit or band_focus==i) and 7 or 5
            rect(x0-r,b+182-dy-r,2*r,2*r,r,band_focus==i and accent or white)
            text(x0,b+259,hz>=1000 and (hz/1000).."k" or tostring(hz),14,white)
        end
        local over=add("flat",mid-77,b+279,154,35,reset_eq)
        rect(mid-77,b+279,154,35,15,white,over and 205 or 230)
        text(mid,b+296,"Sıfırla",18,white)
    end
end

local function page_size() return min(9,max(5,floor((H-216)/34))) end
local function popup()
    local rows=rows_for(sheet)
    local w=sheet=="speed" and 270 or 296
    local a=W-w-16
    local cols=1
    local cap=page_size()
    local pages=math.max(1,math.ceil(#rows/(cap*cols)))
    page=clamp(page,1,pages)
    if focus and focus<=#rows then page=math.ceil(focus/cap) end
    local offset=(page-1)*cap*cols
    local count=max(1,min(cap,math.ceil((#rows-offset)/cols)))
    local unit=min(34,floor((H-211)/count))
    local special=({speed=156,eq=328})[sheet]
    local h=special or unit*count+55
    local b=H-106-h
    menu_height,menu_width=h,w
    hint=nil
    glass(a,b,w,h,15,true)
    add("sheet",a,b,w,h,function()end)
    local has_back=#history>0
    if has_back then button("up",a+21,b+21,"left",nil,go_back,13) end
    local title_size=pages>1 and 17 or 19
    text(a+(has_back and 41 or 16),b+21,headings[sheet],title_size,white,4,"Segoe UI Semibold")
    button("dismiss",a+w-21,b+21,"close",nil,function()show(nil)end,11)
    if pages>1 then
        local center=a+w-93
        button("pg-prev",center-31,b+21,"left",nil,function() focus=nil;page=max(1,page-1) end,11)
        text(center,b+21,page.."/"..pages,14,gray)
        button("pg-next",center+31,b+21,"chev",nil,function() focus=nil;page=min(pages,page+1) end,11)
    end
    rect(a+14,b+42,w-28,1,0,"FFFFFF",217)
    if special then sliders(sheet,a,b);return end
    local size=min(17.5,unit*.59)
    for i=1,min(count*cols,#rows-offset) do
        local v=rows[offset+i]
        local rw=(w-20)/cols
        local left=a+10+floor((i-1)/count)*rw
        local top=b+47+((i-1)%count)*unit
        local mid=top+unit/2
        local right=left+rw-11
        local on=add("row"..i,left,top,rw,unit,v.fn)
        if focus then on=focus==offset+i end
        if on or v.checked then rect(left,top,rw,unit-1,9,v.checked and accent or "FFFFFF",on and 219 or 228) end
        local pad=9
        if v.swatch then
            rect(left+9,mid-7,14,14,7,v.swatch)
            pad=35
        elseif v.ico then
            icon(left+16,mid,v.ico,15,v.checked and accent or white)
            pad=34
        end
        if v.checked then icon(right-4,mid,"check",15,accent);right=right-21 end
        if v.nav then icon(right-4,mid,"chev",12,gray);right=right-24 end
        if v.point then
            local point=v.point
            for j,key in ipairs({"rename","del"}) do
                local bx=right-48+(j-1)*36
                local over=add(key..i,bx-16,mid-unit/2,32,unit,j==2 and v.remove or function()name_point(point)end)
                if over then rect(bx-14,mid-14,28,28,14,"FFFFFF",220) end
                icon(bx,mid,j==1 and "edit" or "trash",14,over and accent or white)
            end
            right=right-75
        elseif v.switch then
            rect(right-35,mid-10,36,20,10,v.switch==1 and accent or "626D73")
            rect(right-(v.switch==1 and 16 or 32),mid-7,14,14,7,v.switch==1 and ink or white)
            right=right-45
        elseif v.step then
            for _,sign in ipairs({-1,1}) do
                local u=right-54+sign*47
                local d=math.min(32,unit-1)
                local hot=add("change"..i..sign,u-d/2,mid-d/2,d,d,function()v.step(sign)end)
                rect(u-13,mid-13,26,26,13,"FFFFFF",hot and 192 or 230)
                text(u,mid-1,sign==1 and "+" or "−",21,white)
            end
            text(right-54,mid,v.value,17,accent)
            right=right-120
        end
        if not v.step and v.value~="" then
            local value=fit(v.value,16,105)
            text(right,mid,value,16,gray,6)
            right=right-measure(value,16)-9
        end
        local label=fit(v.label,size,right-left-pad-3)
        text(left+pad,mid,label,size,v.checked and accent or white,4)
    end
end

local function geometry()
    local w,h=mp.get_osd_size()
    if not w or w<1 or not h or h<1 then return false end
    local dpi=clamp(num("display-hidpi-scale",1),1,2.5)
    local base=clamp(1+.48*(min(w/1920,h/1080)-1),1,1.65)
    local factor=min(w/760,h/490,pref("scale")*max(base,dpi))
    if not sx or w~=floor(W*sx+.5) or h~=floor(H*sy+.5) or W~=floor(w/factor+.5) then
        widths,width_count={},0
    end
    W,H=floor(w/factor+.5),floor(h/factor+.5)
    sx,sy=w/W,h/H
    toolbar=min(1,dpi/sx)
    return true
end
local function pointer()
    local p=native("mouse-pos")
    if p and p.x and sx then x,y=p.x/sx,p.y/sy end
end

-- Only take over navigation while our flyout is visible.
local bound
local function keyboard()
    local enabled=sheet~=nil
    if enabled==bound then return end
    bound=enabled
    for _,key in ipairs({"UP","DOWN","LEFT","RIGHT","ENTER","PGUP","PGDWN"}) do
        local id="panel-"..key
        if not enabled then mp.remove_key_binding(id)
        else mp.add_forced_key_binding(key,id,function()
            if not sheet then return end
            local dir=(key=="LEFT" or key=="UP" or key=="PGUP") and -1 or 1
            if key=="PGUP" or key=="PGDWN" then
                page=max(1,page+dir);focus=nil
            elseif sheet=="speed" then
                if key=="ENTER" then go_back()
                else mp.set_property_number("speed",clamp(floor(num("speed",1)*20+.5+dir)/20,.25,4)) end
            elseif sheet=="eq" then
                band_focus=band_focus or 1
                if key=="ENTER" then go_back()
                elseif key=="LEFT" or key=="RIGHT" then band_focus=clamp(band_focus+dir,1,#bands)
                else gains[band_focus]=clamp(gains[band_focus]-dir,-10,10);equalize() end
            else
                local rows=rows_for(sheet)
                if #rows==0 then return end
                local cap=page_size()
                if key=="UP" or key=="DOWN" then
                    if not focus then focus=math.min(#rows,(page-1)*cap+1)
                    else focus=(focus-1+dir)%#rows+1 end
                    page=math.ceil(focus/cap)
                else
                    local row=rows[focus or ((page-1)*cap+1)]
                    if row and row.step and key~="ENTER" then row.step(dir)
                    elseif key=="LEFT" then go_back()
                    elseif row and row.fn and (key=="ENTER" or row.nav) then
                        if key=="ENTER" and row.point then focus=nil end
                        row.fn()
                    end
                end
            end
            wake()
        end,{repeatable=key~="ENTER"}) end
    end
end

local function render()
    keyboard()
    if not geometry() then return end
    local idle=flag("idle-active") or not get("path")
    local over_bar=x>=0 and y>=0 and (y<=34*toolbar or y>=H-94)
    local visible=idle or sheet or pressed or drag or (active>0 and (over_bar or now()-active<pref("delay")))
    controls,hint={},nil
    if not visible then
        if sharing() then
            local u=toolbar
            canvas=assdraw.ass_new()
            rect(12*u,10*u,55*u,22*u,11*u,"15151A",65)
            rect(20*u,18*u,6*u,6*u,3*u,accent)
            text(43*u,21*u,audio_sharing() and "MCP+" or "MCP",12*u,white,5,"Segoe UI Semibold")
            if overlay.data~=canvas.text or overlay.res_x~=W or overlay.res_y~=H then
                overlay.res_x,overlay.res_y,overlay.data=W,H,canvas.text
                overlay:update()
            end
        elseif overlay.data~="" then overlay:remove();overlay.data="" end
        clear_marks()
        lens(false)
        return
    end
    canvas=assdraw.ass_new()
    menu_height,menu_width=0,0
    if idle then
        home()
        if sheet then popup() end
    else
        hide_mark(38)
        header()
        strip()
        timeline(num("time-pos",0),num("duration",0))
        transport()
        if sheet then popup() end
    end
    lens(not idle)
    if hint then hover(hint[1],hint[2],hint[3]) end
    if overlay.data~=canvas.text or overlay.res_x~=W or overlay.res_y~=H then
        overlay.res_x,overlay.res_y=W,H
        overlay.data=canvas.text
        overlay:update()
    end
end
refresh=function()
    if frame then return end
    frame=mp.add_timeout(1/60,function() frame=nil;render() end)
end
wake=function()
    active=now()
    refresh()
end
local function target()
    for n=#controls,1,-1 do
        local c=controls[n]
        if inside(c.a,c.b,c.w,c.h) then return c end
    end
end
local function adjust(final)
    local f=clamp((x-drag.a)/drag.w,0,1)
    if drag.id=="rate" then
        mp.set_property_number("speed",floor((.25+3.75*f)*20+.5)/20)
    elseif drag.id=="band" then
        local k=drag.band
        local gain=clamp(floor((drag.b+58-y)/5.8+.5),-10,10)
        gains[k]=gain
        if final then equalize() end
    elseif drag.id=="volume" then
        local v=floor(f*100+.5)
        mp.set_property_number("volume",v)
        if v>0 and flag("mute") then mp.set_property_bool("mute",false) end
    elseif num("duration",0)>0 then
        local value=f*100
        if final then
            command("seek",value,"absolute-percent+exact")
        elseif now() - drag.last > 1/15 and drag.fraction~=f then
            command("seek",value,"absolute-percent+keyframes")
            drag.last=now()
        end
    end
    drag.fraction=f
end
local follow
local function stop_follow()
    if follow then follow:kill();follow=nil end
end
local function track_window(c)
    if not win then return end
    local anchor=win.begin()
    if not anchor then return end
    c.anchor=anchor
    stop_follow()
    follow=mp.add_periodic_timer(1/100,function()
        if pressed~=c or not win.held() then
            stop_follow()
            if c.moved and pressed==c then pressed=nil;wake() end
            return
        end
        c.moved=win.move(anchor)
        if c.moved then active=now() end
    end)
end
local function move()
    focus,band_focus=nil,nil
    if not sx then return end
    pointer()
    if drag then adjust(false)
    elseif pressed and pressed.id=="surface" then
        if pressed.anchor then
            if win.held() then pressed.moved=win.move(pressed.anchor) end
        elseif (math.abs(pressed.x-x)>4 or math.abs(pressed.y-y)>4) then
            pressed=nil
            command("begin-vo-dragging")
        end
    end
    wake()
end
local function left(e)
    if not geometry() then return end
    pointer()
    if e.event=="down" or e.event=="press" then
        if #controls==0 then active=now();render() end
        local c=target()
        if sheet and (not c or (flag("idle-active") and c.id~="sheet" and c.id~="look" and (c.id=="ac" or c.id=="son"))) then show(nil);wake();return end
        pressed=c or {id="surface",x=x,y=y,header=y<36*toolbar}
        if not c and e.event=="down" then track_window(pressed) end
        if c and (c.id=="volume" or c.id=="seek" or c.id=="rate" or c.id=="band") then
            drag=c
            drag.last=now()
            adjust(false)
        end
        wake()
    end
    if e.event=="up" or e.event=="press" then
        local c=pressed
        stop_follow()
        pressed=nil
        if drag then
            adjust(true)
            drag=nil
        elseif c and c.id=="surface" and not c.moved and not c.header then
            if not flag("idle-active") and now()-open_at>.28 then
                if tap then tap:kill() end
                tap=mp.add_timeout(.23,function()
                    tap=nil
                    command("cycle","pause")
                end)
            end
        elseif c and c.action and inside(c.a,c.b,c.w,c.h) then c.action() end
        wake()
    end
end
local function double()
    stop_follow()
    if tap then tap:kill();tap=nil end
    open_at=now()
    pressed,drag=nil,nil
    if not target() then
        if y<36*toolbar then restore_or_maximize()
        elseif not flag("idle-active") then command("cycle","fullscreen") end
    end
    wake()
end
local function close_sheet()
    if sheet then go_back()
    elseif flag("fullscreen") then mp.set_property_bool("fullscreen",false)
    else active=0;refresh();return end
    wake()
end

mp.register_script_message("show",function(key)
    if flag("idle-active") and key~="updates" then key="look" end
    if headings[key] then pick(key)();wake() end
end)
mp.add_forced_key_binding("mouse_move","ui-move",move)
mp.add_forced_key_binding("mouse_leave","ui-leave",function() x,y=-1,-1;refresh() end)
mp.add_forced_key_binding("MBTN_LEFT","ui-click",left,{complex=true})
mp.add_forced_key_binding("MBTN_LEFT_DBL","ui-dbl",double)
mp.register_script_message("close",close_sheet)

mp.register_script_message("osc-hide",function() sheet=nil;active=0;refresh() end)
mp.observe_property("osd-dimensions","native",refresh)
mp.observe_property("idle-active","bool",wake)
mp.observe_property("pause","bool",wake)
mp.observe_property("volume","number",wake)
mp.observe_property("mute","bool",wake)
mp.observe_property("speed","number",wake)
mp.observe_property("fullscreen","bool",wake)
mp.observe_property("window-maximized","bool",wake)
mp.observe_property("window-minimized","bool",wake)
mp.observe_property("display-hidpi-scale","number",wake)
mp.observe_property("ontop","bool",wake)
mp.observe_property("user-data/akis","native",refresh)
local start_window=true
mp.observe_property("idle-active","bool",function(_,idle)if idle then start_window=true end end)
mp.register_event("file-loaded",function()
    if start_window and pref("baslat") and num("wid",-1)==-1 and not mini then
        mp.set_property_bool("fullscreen",true)
    end
    start_window=false
    load_points()
    sheet,pressed,drag=nil,nil,nil
    local p=get("path")
    if pref("history") and p and not p:find("://",1,true) then
        p=utils.join_path(get("working-directory",""),p)
        if utils.file_info(p) then recent=p;save("son.txt",p) end
    end
    wake()
end)
mp.register_event("shutdown",function()
    probe:remove()
    save("ses.txt",tostring(floor(num("volume",100)+.5)))
    clear_marks()
end)
mp.add_periodic_timer(.12,function()
    if drag or (sheet and not flag("idle-active")) or (not flag("idle-active") and (overlay.data or "")~="") then refresh() end
end)
local stored=tonumber(read("ses.txt"))
if stored then mp.set_property_number("volume",clamp(stored,0,100)) end
if recent=="" or (recent and not utils.file_info(recent)) then recent=nil end
wake()

mp.add_timeout(5,function() poll_update(false) end)
mp.add_periodic_timer(6*60*60,function() poll_update(false) end)
mp.register_script_message("varsayilan",function()
    if flag("fullscreen") then mp.set_property_bool("fullscreen",false) end
    command("run",path("../Akis.exe"),"--videolari-akisla-ac")
end)
