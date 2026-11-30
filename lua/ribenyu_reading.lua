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
    local text, r = line:match("^([^\t]+)\t([^\t]+)$")
    if text then
      reading[text] = r
    end
  end
  return reading
end

local function filter(input, env)
  local map = load()
  for cand in env:iter() do
    local out = cand
    local r = map[cand.text]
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
