import tkinter as tk
from tkinter import ttk, simpledialog
from common.messagebox import messagebox

class ShopDialog(tk.Toplevel):
    def __init__(self, parent, game_state, is_dm=False, network_or_server=None, get_gold_callback=None):
        super().__init__(parent)
        self.title("Negozi e Botteghe")
        self.minsize(500, 400)
        self.transient(parent)
        self.grab_set()

        from common.theme import apply_modern_window_style
        apply_modern_window_style(self)

        self.game_state = game_state
        self.is_dm = is_dm
        self.network = network_or_server
        self.get_gold_callback = get_gold_callback
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda e: self._on_close())
        
        self.create_widgets()
        self.refresh_shops()

    def _on_close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            if self.winfo_exists():
                self.destroy()
        except Exception:
            pass
        
    def create_widgets(self):
        main_frame = ttk.Frame(self, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        top_frame = ttk.Frame(main_frame)
        top_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(top_frame, text="Seleziona Negozio:", font=("Helvetica", 10, "bold")).pack(side=tk.LEFT)
        self.shop_var = tk.StringVar()
        self.shop_combo = ttk.Combobox(top_frame, textvariable=self.shop_var, state="readonly")
        self.shop_combo.pack(side=tk.LEFT, padx=10)
        self.shop_combo.bind("<<ComboboxSelected>>", self.on_shop_selected)
        
        if self.is_dm:
            ttk.Button(top_frame, text="➕ Nuovo Negozio", command=self.add_shop).pack(side=tk.LEFT, padx=5)
            ttk.Button(top_frame, text="➕ Aggiungi Oggetto", command=self.add_item).pack(side=tk.LEFT, padx=5)
        else:
            self.lbl_gold_badge = ttk.Label(top_frame, text="", font=("Helvetica", 10, "bold"), foreground="#D4AF37")
            self.lbl_gold_badge.pack(side=tk.RIGHT, padx=(8, 0))
            
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        columns = ("name", "price", "stock")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings")
        self.tree.heading("name", text="Oggetto")
        self.tree.heading("price", text="Prezzo (mo)")
        self.tree.heading("stock", text="Disponibilità")
        self.tree.column("name", width=220)
        self.tree.column("price", width=95, anchor=tk.CENTER)
        self.tree.column("stock", width=95, anchor=tk.CENTER)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.config(yscrollcommand=scrollbar.set)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=(10, 0))
        
        if not self.is_dm:
            ttk.Button(btn_frame, text="💰 Compra Selezionato", command=self.buy_item, style="Success.TButton").pack(side=tk.LEFT)
        else:
            ttk.Button(btn_frame, text="❌ Rimuovi Oggetto", command=self.remove_item, style="Danger.TButton").pack(side=tk.LEFT)

    def _get_shops(self):
        if isinstance(self.game_state, dict):
            return self.game_state.get("shops", {})
        return getattr(self.game_state, "shops", {})

    def _update_gold_badge(self):
        if getattr(self, "lbl_gold_badge", None) and self.lbl_gold_badge.winfo_exists():
            gold = 0
            if callable(getattr(self, "get_gold_callback", None)):
                try:
                    gold = int(self.get_gold_callback() or 0)
                except Exception:
                    gold = 0
            self.lbl_gold_badge.config(text=f"💰 {gold} MO")

    def refresh_shops(self, new_game_state=None):
        if new_game_state is not None:
            self.game_state = new_game_state
        shops = self._get_shops()
        shop_names = list(shops.keys())
        self.shop_combo['values'] = shop_names
        if shop_names and (not self.shop_var.get() or self.shop_var.get() not in shop_names):
            self.shop_var.set(shop_names[0])
        self._update_gold_badge()
        self.on_shop_selected()
            
    def on_shop_selected(self, event=None):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        shop_name = self.shop_var.get()
        if not shop_name: return
        
        shops = self._get_shops()
        shop = shops.get(shop_name, {})
        shop_items = shop.get("items")
        if not shop_items:
            raw_inv = shop.get("resolved_inventory") or shop.get("inventory") or []
            shop_items = []
            for raw_it in raw_inv:
                if isinstance(raw_it, dict):
                    raw_p = raw_it.get("price", raw_it.get("cost_gp", raw_it.get("cost", 10)))
                    try:
                        import re as _re
                        p_val = int(_re.search(r"(\d+)", str(raw_p)).group(1)) if isinstance(raw_p, str) and _re.search(r"(\d+)", str(raw_p)) else int(raw_p)
                    except (ValueError, TypeError):
                        p_val = 10
                    shop_items.append({
                        "name": raw_it.get("name", "Oggetto"),
                        "price": max(0, p_val),
                        **({"stock": raw_it["stock"]} if raw_it.get("stock") is not None else {}),
                    })
                else:
                    shop_items.append({"name": str(raw_it), "price": 10})
            if isinstance(shop, dict):
                shop["items"] = shop_items
        for item in shop_items:
            raw_stk = item.get("stock")
            if raw_stk is None:
                stk_lbl = "Illimitato"
            else:
                try:
                    stk_n = int(raw_stk)
                    stk_lbl = "Esaurito (0)" if stk_n <= 0 else str(stk_n)
                except (TypeError, ValueError):
                    stk_lbl = str(raw_stk)
            self.tree.insert("", tk.END, values=(item.get("name"), item.get("price", 0), stk_lbl))

    def add_shop(self):
        name = simpledialog.askstring("Nuovo Negozio", "Nome della bottega:", parent=self)
        if not name: return
        shops = self._get_shops()
        if name not in shops:
            shops[name] = {"items": []}
            self._sync()
            self.refresh_shops()
            self.shop_var.set(name)
            self.on_shop_selected()

    def add_item(self):
        shop_name = self.shop_var.get()
        if not shop_name: return
        name = simpledialog.askstring("Nuovo Oggetto", "Nome dell'oggetto:", parent=self)
        if not name: return
        price = simpledialog.askinteger("Prezzo", f"Prezzo di {name} (in monete d'oro):", parent=self, minvalue=0)
        if price is None: return
        stock = simpledialog.askinteger(
            "Disponibilità (opzionale)",
            f"Quantità in magazzino per {name} (Annulla = scorta illimitata):",
            parent=self,
            minvalue=1,
        )

        shops = self._get_shops()
        entry = {"name": name, "price": price}
        if stock is not None:
            entry["stock"] = int(stock)
        shops[shop_name]["items"].append(entry)
        self._sync()
        self.on_shop_selected()

    def remove_item(self):
        shop_name = self.shop_var.get()
        if not shop_name: return
        sel = self.tree.selection()
        if not sel: return
        item_name = self.tree.item(sel[0], "values")[0]
        
        shops = self._get_shops()
        items = shops[shop_name]["items"]
        shops[shop_name]["items"] = [i for i in items if i.get("name") != item_name]
        self._sync()
        self.on_shop_selected()

    def buy_item(self):
        shop_name = self.shop_var.get()
        if not shop_name: return
        sel = self.tree.selection()
        if not sel: return
        vals = self.tree.item(sel[0], "values")
        item_name = vals[0]
        price = vals[1]
        stock_str = vals[2] if len(vals) > 2 else "Illimitato"
        if str(stock_str).startswith("Esaurito"):
            messagebox.showwarning("Esaurito", f"'{item_name}' non è più disponibile in bottega.", parent=self)
            return
        
        if messagebox.askyesno("Conferma Acquisto", f"Vuoi comprare '{item_name}' per {price} mo?", parent=self):
            if self.network:
                msg = {"type": "BUY_ITEM_REQUEST", "data": {"shop_name": shop_name, "item_name": item_name}}
                if hasattr(self.network, "send") and callable(self.network.send):
                    self.network.send(msg)
                else:
                    from common.network_utils import send_message
                    sock = getattr(self.network, "conn", None) or getattr(self.network, "client_socket", None)
                    if sock:
                        send_message(sock, msg)
        
    def _sync(self):
        if self.is_dm and self.network:
            self.game_state._trigger_gui_update()
            from common.protocol import make_game_state
            from server.network import broadcast
            broadcast(self.network.game_state, make_game_state(self.network.game_state.get_state_dict()))

