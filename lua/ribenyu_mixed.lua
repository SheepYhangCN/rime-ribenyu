-- 混打：最长拼音前缀 + 最长英文后缀，合成一个候选（留学生ビザ / 期間限定メニュー）
local M = {}
local lexicon_ok, lexicon = pcall(require, "ribenyu_lexicon")
local words, english, reading = nil, nil, nil

local function load()
  if words then
    return
  end
  words, english, reading = {}, {}, {}
  if not lexicon_ok or type(lexicon) ~= "table" then
    return
  end
  for line in (lexicon.words or ""):gmatch("[^\n]+") do
    local code, text = line:match("^([^\t]+)\t([^\t]+)\t%d+$")
    if code and not words[code] then
      words[code] = text
    end
  end
  for line in (lexicon.english or ""):gmatch("[^\n]+") do
    local code, text = line:match("^([^\t]+)\t([^\t]+)\t%d+$")
    if code and not english[code] then
      english[code] = text
    end
  end
  for line in (lexicon.reading or ""):gmatch("[^\n]+") do
    local text, r = line:match("^([^\t]+)\t([^\t]+)$")
    if text then
      reading[text] = r
    end
  end
end

local function translator(input, seg)
  load()
  if not next(words) then
    return
  end
  local yielded = 0
  for cut = #input - 2, 2, -1 do
    local head, tail = input:sub(1, cut), input:sub(cut + 1)
    local w, e = words[head], english[tail]
    if w and e and tail:match("^[a-z]+$") then
      local text = w
      if #e <= #w and w:sub(-#e) ~= e then
        text = w .. e
      end
      local r1, r2 = reading[w], reading[e]
      local comment = nil
      if r1 and r2 and text ~= w then
        comment = r1 .. r2
      elseif r1 then
        comment = r1
      end
      yield(Candidate("mixed", seg.start, seg._end, text, comment))
      yielded = yielded + 1
      if yielded >= 3 then
        break
      end
    end
  end
end

return { func = translator }
