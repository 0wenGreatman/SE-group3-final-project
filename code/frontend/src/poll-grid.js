export const halfHourTimes = Array.from({ length: 49 }, (_, n) => `${String(Math.floor(n / 2)).padStart(2, "0")}:${n % 2 ? "30" : "00"}`);
const timeFormatter = new Intl.DateTimeFormat("zh-TW", { timeZone: "Asia/Taipei", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
export const slotTime = value => timeFormatter.format(value);
export function paintSlots(selected, ids, enabled) {
  const next = new Set(selected);
  ids.forEach(id => enabled ? next.add(id) : next.delete(id));
  return [...next];
}
export function continuousSelection(slots, ids) {
  const chosen = slots.filter(slot => ids.includes(slot.id)).sort((a, b) => a.start - b.start);
  return chosen.length > 0 && chosen.length === ids.length && new Set(ids).size === ids.length && chosen.every((slot, index) => slot.date === chosen[0].date && (!index || chosen[index - 1].end === slot.start));
}
