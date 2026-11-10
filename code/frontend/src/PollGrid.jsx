import { useEffect, useRef } from "react";
import { paintSlots, slotTime } from "./poll-grid.js";
import "./polls.css";

export function PollGrid({ slots, selected = [], onChange, disabled = false, counts, label = "可參與時段" }) {
  const drag = useRef(null);
  const selectedRef = useRef(selected);
  const changeRef = useRef(onChange);
  changeRef.current = onChange;
  selectedRef.current = selected;
  useEffect(() => {
    const end = () => { drag.current = null; };
    const cancel = () => {
      if (drag.current) {
        selectedRef.current = drag.current.base;
        changeRef.current?.(drag.current.base);
        drag.current = null;
      }
    };
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", cancel);
    window.addEventListener("blur", cancel);
    return () => { window.removeEventListener("pointerup", end); window.removeEventListener("pointercancel", cancel); window.removeEventListener("blur", cancel); };
  }, []);
  const paint = (id, active) => { const next = paintSlots(selectedRef.current, [id], active); selectedRef.current = next; onChange?.(next); };
  const days = [...new Set(slots.map(s => s.date))];
  const times = [...new Set(slots.map(s => slotTime(s.start)))].sort();
  const cells = new Map(slots.map(s => [`${s.date}/${slotTime(s.start)}`, s]));
  const maximum = counts ? Math.max(0, ...Object.values(counts)) : 0;
  const dragTo = slot => {
    const gesture = drag.current;
    const columns = [days.indexOf(gesture.anchor.date), days.indexOf(slot.date)].sort((a, b) => a - b);
    const rows = [times.indexOf(slotTime(gesture.anchor.start)), times.indexOf(slotTime(slot.start))].sort((a, b) => a - b);
    const ids = slots.filter(s => { const x = days.indexOf(s.date), y = times.indexOf(slotTime(s.start)); return x >= columns[0] && x <= columns[1] && y >= rows[0] && y <= rows[1]; }).map(s => s.id);
    const next = paintSlots(gesture.base, ids, gesture.active);
    selectedRef.current = next; onChange?.(next);
  };
  return <>{counts && <p className="poll-legend"><span className="heat-low" />0 人 <span className="heat-high" />較多人（最高 {maximum} 人）</p>}<div className="poll-grid" role="group" aria-label={label}>
    {days.map(day => <div key={day} className="poll-column"><h3>{day}</h3>{times.map(time => { const slot = cells.get(`${day}/${time}`); return slot ? <button
      key={slot.id} type="button" disabled={disabled} aria-pressed={selected.includes(slot.id)}
      aria-label={`${day} ${slotTime(slot.start)} 至 ${slotTime(slot.end)}${counts ? `，${counts[slot.id]} 人可參加` : ""}`}
      className={`poll-slot ${selected.includes(slot.id) ? "selected" : ""}`}
      style={counts ? { backgroundColor: `hsl(140 25% ${96 - (maximum ? counts[slot.id] / maximum : 0) * 63}%)`, color: maximum && counts[slot.id] / maximum > 0.6 ? "white" : "#314337" } : undefined}
      onPointerDown={e => { if (disabled || e.button !== 0) return; e.preventDefault(); e.currentTarget.focus(); drag.current = { active: !selectedRef.current.includes(slot.id), anchor: slot, base: selectedRef.current }; paint(slot.id, drag.current.active); }}
      onPointerEnter={e => { if (!disabled && drag.current && e.buttons === 1) dragTo(slot); }}
      onClick={e => { if (!disabled && e.detail === 0) paint(slot.id, !selectedRef.current.includes(slot.id)); }}>
      <span>{slotTime(slot.start)}–{slotTime(slot.end) === "00:00" ? "24:00" : slotTime(slot.end)}</span>{counts && <strong>{counts[slot.id]} 人</strong>}
    </button> : <div key={time} className="poll-slot unavailable" aria-label={`${day} ${time} 不在候選範圍`}>{time} —</div>; })}</div>)}
  </div></>;
}
