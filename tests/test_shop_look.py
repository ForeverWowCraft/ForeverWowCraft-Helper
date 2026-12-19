"""The shopping list in the shared frame (1.9.0, the UI experiment). Until then it had the game's dialog frame and twelve
fixed rows, and an entry past the twelfth was not shown at all.

What is held here: the list is in the frame every window of ours has, its title bar with the total; every entry has a row,
with its item's icon tile, under a scroll bar that is only needed past twelve rows (the visible part stays twelve rows tall);
a heading row has no tile. Buying is as before (test_ingame.py holds the auction house's two clicks and the vendor's).

Needs a Lua: `pip install lupa`; without it this says so and passes.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from test_ingame import _game, lupa  # noqa: E402

ROW_H = 34


def test_every_entry_has_a_row_under_a_scroll_bar_past_twelve():
    if lupa is None:
        print("skipped: no Lua here (pip install lupa)")
        return
    lua = _game()
    lua.execute("""
      local entries = { title = "Fifteen things" }
      for i = 1, 15 do table.insert(entries, { item = 3000 + i, units = 2, have = 0, price = 100 }) end
      table.insert(entries, 8, { heading = "Then: what comes after" })
      ns.ShowShopping(entries)
    """)
    shop = lambda path: lua.eval("ForeverWowCraftShop." + path)  # noqa: E731
    assert shop("shown") is True and shop("title.text") == "Fifteen things"
    assert lua.eval("#ForeverWowCraftShop.rows") == 16 and all(shop(f"rows[{i}].shown") for i in range(1, 17))
    assert shop("rows[16].entry.item") == 3015 and shop("rows[16].need.text") == "need 2, have 0"
    assert shop("rows[8].name.text") == "Then: what comes after" and shop("rows[8].tile.shown") is False
    assert shop("rows[1].tile.shown") is True
    assert shop("body.height") == 16 * ROW_H and shop("scroll.height") == 12 * ROW_H           # twelve in sight, the rest scrolled to
    assert shop("sub.text").startswith("about ")                                                # 15 x 2 at 1s: the total
    lua.execute('ns.ShowShopping({ title = "Two", { item = 3001, units = 1, have = 0 }, { item = 3002, units = 1, have = 0 } })')
    assert shop("rows[3].shown") is False and shop("scroll.height") == 2 * ROW_H and shop("sub.text") == ""


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
