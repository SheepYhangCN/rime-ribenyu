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
  local raw = ""
  if env and env.engine and env.engine.context and env.engine.context.input then
    raw = env.engine.context.input:gsub("%s+", "")
  end
  for cand in env:iter() do
    local out = cand
    local per = map[cand.text]
    local r = nil
    if type(per) == "string" then
      r = per
    elseif per then
      r = per[raw]
      if not r then
        -- 该词形只有一个读音时，即使输入码对不上也安全（如罗马字长音变体）
        local only, n = nil, 0
        for _, v in pairs(per) do
          only = v
          n = n + 1
        end
        if n == 1 then
          r = only
        end
      end
    end
    if r then
      local ok, shadow = pcall(ShadowCandidate, cand, cand.type, cand.text, r)
      if ok and shadow then
        out = shadow
      end
    end
    yield(out)
  end
end

return { filter = filter, func = filter }
