-- 罗马字 -> 假名：词典外的词形（ます形、助词、拟声词）也能直接出来
local M = {}
local table_ok, blob = pcall(require, "ribenyu_romaji_table")
local map, maxlen = nil, 4

local function load()
  if map then
    return
  end
  map = {}
  if table_ok and type(blob) == "string" then
    for line in blob:gmatch("[^\n]+") do
      local r, k = line:match("^([^\t]+)\t([^\t]+)$")
      if r then
        map[r] = k
        if #r > maxlen then
          maxlen = #r
        end
      end
    end
  end
end

local function convert(s)
  local out, i, n = {}, 1, #s
  while i <= n do
    local c = s:sub(i, i)
    if c == "-" then
      out[#out + 1] = "ー"
      i = i + 1
    elseif s:sub(i, i + 2) == "tch" and i > 1 then
      out[#out + 1] = "っ"
      i = i + 1
    elseif c == "m" and i > 1 and s:sub(i + 1, i + 1):match("[bpm]") then
      out[#out + 1] = "ん"
      i = i + 1
    elseif c:match("[bcdfghjklmpqrstvwxyz]") and s:sub(i + 1, i + 1) == c then
      out[#out + 1] = "っ"
      i = i + 1
    elseif c == "n" and s:sub(i + 1, i + 1) == "'" then
      out[#out + 1] = "ん"
      i = i + 2
    elseif c == "n" and (i == n or not s:sub(i + 1, i + 1):match("[aeiouy]")) then
      out[#out + 1] = "ん"
      i = i + 1
    else
      local matched = false
      for len = maxlen, 1, -1 do
        local sub = s:sub(i, i + len - 1)
        if #sub == len and map[sub] then
          out[#out + 1] = map[sub]
          i = i + len
          matched = true
          break
        end
      end
      if not matched then
        return nil
      end
    end
  end
  return table.concat(out)
end

local function translator(input, seg)
  load()
  if not next(map) then
    return
  end
  local kana = convert(input)
  if not kana or kana == "" then
    return
  end
  -- Candidate() 的 comment 是必填参数，这里显式传空串；注释用 comment 属性赋值。
  yield(Candidate("kana", seg.start, seg._end, kana, ""))
end

return { func = translator }
