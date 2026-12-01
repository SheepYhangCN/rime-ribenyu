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
    local text, code, r = line:match("^([^\t]+)\t([^\t]+)\t([^\t]+)$")
    if text then
      reading[text] = reading[text] or {}
      reading[text][code] = r
    else
      local t2, k2 = line:match("^([^\t]+)\t([^\t]+)$")
      if t2 then
        reading[t2] = k2
      end
    end
  end
end

local function reading_of(text, code)
  local per = reading[text]
  if type(per) == "string" then
    return per
  end
  if per then
    return per[code]
  end
  return nil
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
      if w:sub(-#e) ~= e then
        text = w .. e
      end
      local r1, r2 = reading_of(w, head), reading_of(e, tail)
      local comment = nil
      if r1 and r2 and text ~= w then
        comment = r1 .. r2
      elseif r1 then
        comment = r1
      end
      -- 第 5 个参数给空串再用属性补注释，理由同 ribenyu_kana.lua。
      local cand = Candidate("mixed", seg.start, seg._end, text, "")
      if comment then
        pcall(function()
          cand.comment = comment
        end)
      end
      yield(cand)
      yielded = yielded + 1
      if yielded >= 3 then
        break
      end
    end
  end
end

return { func = translator }
