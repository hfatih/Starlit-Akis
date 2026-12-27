-- SPDX-License-Identifier: GPL-3.0-only
-- Akış · Windows / mpv v0.42.0
local input = require "mp.input"
local utils = require "mp.utils"
local get, num = mp.get_property, mp.get_property_number
local mode, mem, style = "otomatik", "auto", ""
local fast, panel, picking = false, false, false
local cache_sec, bad, prev, grace = 20, 0, 0, 0
local labels = {otomatik="Otomatik", akici="Akıcı", dengeli="Dengeli", kaliteli="Kaliteli"}
local decoders = {auto="Otomatik", d3d11va="D3D11VA", no="İşlemci"}
local assdraw = require "mp.assdraw"
local screen = mp.create_osd_overlay("ass-events")

local function publish(key, value)
    mp.set_property_native("user-data/akis/" .. key, value)
end

local function drops()
    return num("frame-drop-count", 0) + num("decoder-frame-drop-count", 0)
end

local function settle()
    bad, prev, grace = 0, drops(), mp.get_time() + 2
end

local function adapt()
    local s = mode
    if mode == "otomatik" then
        local fps = num("container-fps", 0) * num("speed", 1)
        local large = num("width", 0) * num("height", 0) >= 8000000
        s = (fast or fps >= 100 or large) and "akici" or "dengeli"
    end
    if s == style then return end
    local scaler = ({akici="bilinear", dengeli="spline36", kaliteli="ewa_lanczossharp"})[s]
    mp.set_property("scale", scaler)
    mp.set_property("dscale", s == "akici" and "bilinear" or "mitchell")
    mp.set_property_bool("correct-downscaling", s ~= "akici")
    mp.set_property_bool("linear-downscaling", s == "kaliteli")
    style = s
    publish("etkin", style)
    settle()
end

local function cache()
    local long = num("duration",0) >= 3600 or get("file-format",""):find("mpegts", 1, true)
    cache_sec = tonumber(mem) or (long and 90 or 20)
    mp.set_property_number("cache-secs", cache_sec)
    publish("bellek", mem)
end

local function mode_text()
    if mode ~= "otomatik" then return labels[mode] end
    return "Otomatik / " .. labels[style]
end

local function draw()
    if not panel then return end
    local width, height = mp.get_osd_size()
    if not height or not width or height <= 0 or width <= 0 then return end
    local decoder = get("hwdec-current","no")
    if decoder == "no" or decoder == "" then decoder = "İşlemci" end
    local compact=width/height<1.05
    screen.res_x, screen.res_y = math.floor(720*width/height),720
    local a = assdraw.ass_new()
    local function pane(x,y,w,h,r,c,alpha)
        a:new_event()
        a:append(string.format("{\\an7\\pos(%d,%d)\\bord0\\shad0\\1c&H%s&\\alpha&H%s&}",x,y,c,alpha))
        a:draw_start()
        a:round_rect_cw(0,0,w,h,r,r)
        a:draw_stop()
    end
    local function label(y,s,c)
        a:new_event()
        a:append(string.format("{\\an4\\pos(37,%d)\\fnSegoe UI\\fs18\\bord0\\shad0\\1c&H%s&}%s",y,c,s))
    end
    local top=compact and 108 or 68
    local w=math.min(333,screen.res_x-37)
    pane(18,top,w,91,18,"E5D9FF","A8")
    pane(19,top+1,w-2,89,17,"1F141E","16")
    label(top+22,string.format("%.2f FPS   ·   %.0f Hz   ·   %d kare kaybı",num("container-fps",0),num("display-fps",0),drops()),"C2AEFF")
    label(top+46,string.format("%s   ·   %s   ·   %.2f×",mode_text(),decoder,num("speed",1)),"F7F7FF")
    label(top+69,string.format("Ön bellek   %.1f / %d sn",num("demuxer-cache-duration",0),cache_sec),"DDD0DF")
    screen.z=50
    screen.data=a.text
    screen:update()
end

mp.register_script_message("mod", function(value)
    if value ~= "otomatik" and value ~= "akici" and value ~= "kaliteli" then return end
    mode, fast = value, false
    publish("mod", mode)
    settle()
    adapt()
    draw()
    mp.osd_message("Görüntü   " .. mode_text())
end)

mp.register_script_message("cozum", function(value)
    if value == "degistir" then value = get("hwdec") == "no" and "auto" or "no" end
    if not decoders[value] then return end
    mp.set_property("hwdec", value)
    publish("cozum", value)
    settle()
    mp.osd_message("Video çözme   " .. decoders[value])
end)

mp.register_script_message("bellek", function(value)
    if value ~= "auto" and value ~= "10" and value ~= "45" and value ~= "90" then return end
    mem = value
    cache()
    draw()
    mp.osd_message("Ön bellek hedefi   " .. cache_sec .. " sn")
end)

mp.register_script_message("panel",function()
    panel = not panel
    publish("panel",panel)
    if panel then draw() else screen:remove() end
end)

mp.register_script_message("git", function()
    if not mp.get_property_bool("seekable") then return end
    input.get({
        prompt = "Zamana git (1:23:45 veya 83:45)  ",
        submit = function(v)
            v = v:match("^%s*(.-)%s*$")
            local h,m,s = v:match("^(%d+):(%d%d?):(%d%d?)$")
            if not h then m,s = v:match("^(%d+):(%d%d?)$") end
            if not m then s = v:match("^(%d+)$") end
            if not s or (m and tonumber(s)>59) or (h and tonumber(m)>59) then
                mp.osd_message("Geçersiz zaman")
                return
            end
            local t = (tonumber(h) or 0)*3600 + (tonumber(m) or 0)*60 + tonumber(s)
            if t >= num("duration",math.huge) then
                mp.osd_message("Bu zaman videonun dışında")
            else
                mp.commandv("seek", t, "absolute+exact")
            end
        end
    })
end)

mp.register_script_message("ac",function(purpose)
    local action = ({ekle="--ekle",altyazi="--altyazi"})[purpose] or "--sec"
    if picking then return end
    picking = true
    local exe = mp.command_native({"expand-path","~~/../Akis.exe"})
    mp.command_native_async({name="subprocess",args={exe,action},
        playback_only=false,capture_stdout=true}, function(ok,res)
        picking = false
        if not ok or res.status ~= 0 then
            mp.osd_message("Dosya seçici açılamadı")
            return
        end
        for path in (res.stdout or ""):gmatch("[^\r\n]+") do
            if utils.file_info(path) then
                if action=="--altyazi" then
                    mp.commandv("sub-add",path,"select")
                elseif action=="--ekle" then
                    mp.commandv("loadfile",path,"append+play")
                else
                    if num("time-pos",0) > 1 then mp.commandv("write-watch-later-config") end
                    mp.commandv("loadfile",path,"replace")
                end
            end
        end
    end)
end)

-- MPEG-TS can seek to the next GOP, even with a .mp4 extension.
-- Apply before the initial resume seek; other containers keep mpv defaults.
mp.add_hook("on_preloaded", 50, function()
    if get("file-format",""):find("mpegts", 1, true) then
        mp.set_property_number("file-local-options/hr-seek-demuxer-offset", 5)
    end
end)

mp.register_event("file-loaded", function()
    fast = false
    cache()
    settle()
    adapt()
    draw()
end)
mp.register_event("end-file", function() screen:remove() end)
mp.register_event("seek", settle)
mp.register_event("playback-restart", settle)
mp.observe_property("speed", "number", function() adapt(); settle() end)
mp.observe_property("container-fps", "number", adapt)
mp.observe_property("pause", "bool", settle)
mp.add_periodic_timer(1, function()
    if mp.get_property_bool("idle-active") then return end
    local current = drops()
    if mode == "otomatik" and style == "dengeli" and mp.get_time() >= grace
        and not mp.get_property_bool("pause") and not mp.get_property_bool("seeking") then
        bad = current - prev >= 3 and bad+1 or 0
        if bad >= 2 then
            fast = true
            adapt()
            mp.osd_message("Kare kaybı algılandı   ·   Akıcı moda geçildi")
        end
    else
        bad = 0
    end
    prev = current
    draw()
end)
publish("mod",mode)
publish("bellek",mem)
publish("panel",panel)
publish("cozum",get("hwdec","auto"))
