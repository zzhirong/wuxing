-- 五形（wuxing）日期/时间/星期 Lua 翻译器
-- 在 wuxing.schema.yaml 中通过 `lua_translator@*wuxing_date` 加载，不覆盖用户原有 rime.lua
-- 触发码：
--   orq -> 当前日期（2026-12-11 / 2026年12月11日 / 2026/12/11 / 20261211）
--   osj -> 当前时间（22:15:00 / 22:15 / 2026-12-11 22:15:00）
--   oxq -> 当前星期（星期五 / 周五）

local WEEKDAYS = { "日", "一", "二", "三", "四", "五", "六" }

local function translator(input, seg)
    if input == "orq" then
        local t = os.date("*t")
        local items = {
            os.date("%Y-%m-%d"),
            string.format("%d年%d月%d日", t.year, t.month, t.day),
            os.date("%Y/%m/%d"),
            os.date("%Y%m%d"),
        }
        for _, text in ipairs(items) do
            local cand = Candidate("date", seg.start, seg._end, text, "")
            cand.quality = 100
            yield(cand)
        end
    elseif input == "osj" then
        local items = {
            os.date("%H:%M:%S"),
            os.date("%H:%M"),
            os.date("%Y-%m-%d %H:%M:%S"),
        }
        for _, text in ipairs(items) do
            local cand = Candidate("time", seg.start, seg._end, text, "")
            cand.quality = 100
            yield(cand)
        end
    elseif input == "oxq" then
        local wday = WEEKDAYS[tonumber(os.date("%w")) + 1]
        for _, text in ipairs({ "星期" .. wday, "周" .. wday }) do
            local cand = Candidate("week", seg.start, seg._end, text, "")
            cand.quality = 100
            yield(cand)
        end
    end
end

return translator
