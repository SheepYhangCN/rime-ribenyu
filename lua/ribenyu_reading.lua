-- 候选注释：给命中的词条补平假名读音（数据来自 ribenyu_lexicon.lua）
local M = {}
local lexicon_ok, lexicon = pcall(require, "ribenyu_lexicon")
local reading = nil

local function load()
  if reading then
    return reading
  end
  reading = {}
  if not lexicon_ok or type(lexicon) ~= "table" then
    return reading
  end
  for line in (lexicon.reading or ""):gmatch("[^\n]+") do
    local text, code, r = line:match("^([^\t]+)\t([^\t]+)\t([^\t]+)$")
    if text and code then
      reading[text] = reading[text] or {}
      reading[text][code] = r
    else
      local t2, k2 = line:match("^([^\t]+)\t([^\t]+)$")
      if t2 then
        reading[t2] = k2
      end
    end
  end
  return reading
end

local function filter(input, env)
  local map = load()
  local raw, loose = "", ""
  if env and env.engine and env.engine.context and env.engine.context.input then
    -- 方案 speller/delimiter 是 " '"，空格与单引号都可能出现在输入里：
    -- 先去空格精确匹配（编码本身可能带单引号，如 hon'ya ほんや），
    -- 再去单引号兜底（用户按音节打 ch'usheng 时查 chusheng）。
    raw = env.engine.context.input:gsub("%s+", "")
    loose = raw:gsub("'", "")
  end
  -- filter 的第一个参数是候选项列表（Translation），用 input:iter() 遍历；
  -- env 上只有 engine 与 path。
  for cand in input:iter() do
    local per = map[cand.text]
    local r = nil
    if type(per) == "string" then
      r = per
    elseif per then
      r = per[raw] or per[loose]
    end
    if r then
      -- 复杂候选项的注释挂在 get_genuine() 返回的真实候选项上；
      -- 拿不到（或该类型不允许改注释）就保持原样。
      pcall(function()
        local genuine = cand:get_genuine()
        if genuine then
          genuine.comment = r
        end
      end)
    end
    yield(cand)
  end
end

return { filter = filter, func = filter }
