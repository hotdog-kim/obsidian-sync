#!/usr/bin/env osascript -l JavaScript
// Reads Things 3 "Today" list (and items with today's due date) and emits JSON.
// Used by generate_daily_note.py to populate the daily note's Tasks section.

function run() {
    const Things = Application("Things3");
    const out = { items: [], synced_at: new Date().toISOString() };

    const safeName = (obj) => {
        try { return obj ? obj.name() : null; } catch (e) { return null; }
    };

    const seen = new Set();
    const startOfToday = new Date();
    startOfToday.setHours(0, 0, 0, 0);
    const endOfToday = new Date(startOfToday.getTime() + 24 * 60 * 60 * 1000);

    const addTodo = (t, list) => {
        let id;
        try { id = t.id(); } catch (e) { return; }
        if (seen.has(id)) return;
        try { if (t.status() !== "open") return; } catch (e) { return; }
        seen.add(id);
        out.items.push({
            id: id,
            name: (() => { try { return t.name(); } catch (e) { return ""; } })(),
            project: safeName(t.project()),
            area: safeName(t.area()),
            tags: (() => { try { return t.tagNames(); } catch (e) { return ""; } })(),
            due_date: (() => { try { const d = t.dueDate(); return d ? d.toISOString() : null; } catch (e) { return null; } })(),
            list: list
        });
    };

    // 1) Items in the Today list
    try {
        const todayTodos = Things.lists.byName("Today").toDos();
        for (const t of todayTodos) addTodo(t, "Today");
    } catch (e) {}

    // 2) Items with due date today (across other lists) — catches scheduled-but-not-yet-due items
    try {
        const anytimeTodos = Things.lists.byName("Anytime").toDos();
        for (const t of anytimeTodos) {
            let due;
            try { due = t.dueDate(); } catch (e) { continue; }
            if (!due) continue;
            if (due >= startOfToday && due < endOfToday) addTodo(t, "Anytime (due today)");
        }
    } catch (e) {}

    return JSON.stringify(out, null, 2);
}
