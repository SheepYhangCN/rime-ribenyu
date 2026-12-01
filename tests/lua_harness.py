"""用 lupa 执行 lua/ 下的真实 translator 与 filter。

这样测试和实现共用同一份 Lua 逻辑，避免 Python 里再写一遍判定。
依赖可选：pip install lupa；缺少时 tests/check.py 会跳过 Lua 部分。
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LUA_DIR = os.path.join(ROOT, "lua")

PRELUDE = r"""
function Candidate(t, s, e, text, comment)
  local c = { type = t, start = s, _end = e, text = text, comment = comment }
  c.get_genuine = function(self) return self end
  return c
end

function ShadowCandidate(item, t, text, comment)
  return { type = t or item.type, start = item.start, _end = item._end,
           text = text or item.text, comment = comment or item.comment }
end

function _translate(module_name, input)
  local m = require(module_name)
  local out = {}
  _G.yield = function(c) out[#out + 1] = { text = c.text, comment = c.comment, type = c.type } end
  m.func(input, { start = 0, _end = #input })
  return out
end

function _filter(module_name, input, raw)
  local m = require(module_name)
  local items = { Candidate("test", 0, #input, input, nil) }
  local out = {}
  -- 与真实 librime-lua 一致：filter(input, env)，input 是候选项列表，
  -- 用 input:iter() 遍历；env 只带 engine。
  local translation = {}
  function translation:iter()
    local idx = 0
    return function()
      idx = idx + 1
      return items[idx]
    end
  end
  local env = { engine = { context = { input = raw or input } } }
  _G.yield = function(c) out[#out + 1] = { text = c.text, comment = c.comment, type = c.type } end
  m.filter(translation, env)
  return out
end
"""


class LuaHarness:
    def __init__(self, lua_dir=LUA_DIR):
        from lupa import LuaRuntime  # noqa: F401  (缺少时由调用方捕获)

        self.lua = LuaRuntime()
        self.lua.execute(PRELUDE)
        path = lua_dir.replace("\\", "/")
        self.lua.execute('package.path = "%s/?.lua;" .. package.path' % path)

    @staticmethod
    def _rows(table):
        return [
            {"text": v["text"], "comment": v["comment"], "type": v["type"]}
            for v in table.values()
        ]

    def translate(self, module, text):
        return self._rows(self.lua.globals()._translate(module, text))

    def filter(self, module, text, raw=None):
        return self._rows(self.lua.globals()._filter(module, text, raw or text))
