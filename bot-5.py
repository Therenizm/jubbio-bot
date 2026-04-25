import os, json, asyncio, aiohttp, websockets, re
from datetime import datetime

TOKEN = "17aec3a9605f3e53640bd66188eb9f483cd7a8a7bff5fbcc18416e25a3c7ed0f"
BASE_URL = "https://gateway.jubbio.com/api/v1/bot"
GATEWAY_URL = "wss://realtime.jubbio.com/ws/bot"
HEADERS = {"Authorization": f"Bot {TOKEN}", "Content-Type": "application/json"}
INTENTS = 33281
PREFIX = "!"
COLOR_MAIN = 0x2C2F5B
COLOR_ACC = 0x7B68EE
DATA_FILE = "data.json"

def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

async def api_get(session, path):
    async with session.get(f"{BASE_URL}{path}", headers=HEADERS) as r:
        if r.status == 200:
            return await r.json()
        return None

async def api_post(session, path, payload):
    async with session.post(f"{BASE_URL}{path}", headers=HEADERS, json=payload) as r:
        if r.status in (200, 201, 204):
            try:
                return await r.json()
            except Exception:
                return {}
        text = await r.text()
        print(f"[API ERROR] {path} -> {r.status} {text[:100]}")
        return None

async def api_put(session, path, payload=None):
    async with session.put(f"{BASE_URL}{path}", headers=HEADERS, json=payload or {}) as r:
        return r.status in (200, 201, 204)

async def api_delete(session, path):
    async with session.delete(f"{BASE_URL}{path}", headers=HEADERS) as r:
        return r.status in (200, 204)

async def send_msg(session, message, content=None, embed=None):
    guild_id = message.get("guild_id")
    channel_id = message["channel_id"]
    payload = {}
    if content:
        payload["content"] = content
    if embed:
        payload["embeds"] = [embed]
    path = f"/guilds/{guild_id}/channels/{channel_id}/messages"
    return await api_post(session, path, payload)

async def send_to(session, guild_id, channel_id, content=None, embed=None):
    payload = {}
    if content:
        payload["content"] = content
    if embed:
        payload["embeds"] = [embed]
    path = f"/guilds/{guild_id}/channels/{channel_id}/messages"
    return await api_post(session, path, payload)

def embed(title, desc, color=COLOR_MAIN, fields=None, footer=None):
    e = {"title": title, "description": desc, "color": color,
         "timestamp": datetime.utcnow().isoformat()}
    if fields:
        e["fields"] = fields
    if footer:
        e["footer"] = {"text": footer}
    return e

BURCLAR = ["Koc","Boga","Ikizler","Yengec","Aslan","Basak",
           "Terazi","Akrep","Yay","Oglak","Kova","Balik"]

async def cmd_ping(session, msg):
    t1 = datetime.utcnow()
    await send_msg(session, msg, content="Pong!")
    ms = int((datetime.utcnow() - t1).total_seconds() * 1000)
    await send_msg(session, msg, embed=embed("Pong!", f"Gecikme: **{ms}ms**", COLOR_ACC, footer="Jubbio Bot"))

async def cmd_sunucu(session, msg):
    gid = msg.get("guild_id")
    if not gid:
        return
    guild = await api_get(session, f"/guilds/{gid}")
    if not guild:
        await send_msg(session, msg, content="Sunucu bilgisi alinamadi.")
        return
    await send_msg(session, msg, embed=embed(
        guild.get("name", "Sunucu"), "Sunucu bilgileri", COLOR_MAIN,
        fields=[
            {"name": "ID", "value": str(guild.get("id", "-")), "inline": True},
            {"name": "Sahip", "value": str(guild.get("owner_id", "-")), "inline": True},
            {"name": "Uyeler", "value": str(guild.get("member_count", "-")), "inline": True},
        ], footer="Jubbio Bot"))

async def cmd_kullanici(session, msg, args):
    gid = msg.get("guild_id")
    user_id = msg["author"]["id"]
    if args:
        mm = re.match(r"<@!?(\d+)>", args[0])
        if mm:
            user_id = mm.group(1)
    member = await api_get(session, f"/guilds/{gid}/members/{user_id}")
    u = member.get("user", {}) if member else msg["author"]
    await send_msg(session, msg, embed=embed(
        u.get("username", "?"), "Kullanici bilgileri", COLOR_ACC,
        fields=[{"name": "ID", "value": str(u.get("id", "-")), "inline": True}],
        footer="Jubbio Bot"))

async def cmd_cinsiyet(session, msg, args):
    if not args:
        await send_msg(session, msg, content="Kullanim: !cinsiyet erkek veya !cinsiyet kadin")
        return
    secim = args[0].lower()
    if secim not in ("erkek", "kadin"):
        await send_msg(session, msg, content="Gecerli secenekler: erkek, kadin")
        return
    gid = msg.get("guild_id")
    uid = msg["author"]["id"]
    data = load_data()
    role_id = data.get("guilds", {}).get(gid, {}).get("cinsiyet_roles", {}).get(secim)
    if not role_id:
        await send_msg(session, msg, content=f"{secim} icin rol ayarlanmamis.")
        return
    ok = await api_put(session, f"/guilds/{gid}/members/{uid}/roles/{role_id}")
    if ok:
        await send_msg(session, msg, embed=embed("Rol Verildi", f"{secim.capitalize()} rolun verildi!", COLOR_ACC))
    else:
        await send_msg(session, msg, embed=embed("Hata", "Rol verilemedi.", 0xFF4444))

async def cmd_burc(session, msg, args):
    if not args:
        await send_msg(session, msg, content="Kullanim: !burc <burc_adi>")
        return
    burc = args[0].capitalize()
    if burc not in BURCLAR:
        await send_msg(session, msg, content=f"Gecerli burclar: {', '.join(BURCLAR)}")
        return
    gid = msg.get("guild_id")
    uid = msg["author"]["id"]
    data = load_data()
    role_id = data.get("guilds", {}).get(gid, {}).get("burc_roles", {}).get(burc)
    if not role_id:
        await send_msg(session, msg, content=f"{burc} icin rol ayarlanmamis.")
        return
    ok = await api_put(session, f"/guilds/{gid}/members/{uid}/roles/{role_id}")
    if ok:
        await send_msg(session, msg, embed=embed("Burc Rolun Verildi", f"{burc} rolun verildi!", COLOR_ACC))
    else:
        await send_msg(session, msg, embed=embed("Hata", "Rol verilemedi.", 0xFF4444))

async def cmd_burclar(session, msg):
    await send_msg(session, msg, embed=embed("Burclar", "!burc <isim> ile sec:\n\n" + ", ".join(BURCLAR), COLOR_MAIN))

async def cmd_ban(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !ban <@kullanici> [sebep]")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    reason = " ".join(args[1:]) if len(args) > 1 else "Sebep belirtilmedi"
    ok = await api_put(session, f"/guilds/{gid}/bans/{tid}", {"reason": reason})
    if ok:
        await send_msg(session, msg, embed=embed("Ban", f"<@{tid}> banlandi. Sebep: {reason}", 0xFF4444))
    else:
        await send_msg(session, msg, embed=embed("Hata", "Ban basarisiz.", 0xFF4444))

async def cmd_kick(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !kick <@kullanici> [sebep]")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    reason = " ".join(args[1:]) if len(args) > 1 else "Sebep belirtilmedi"
    ok = await api_delete(session, f"/guilds/{gid}/members/{tid}")
    if ok:
        await send_msg(session, msg, embed=embed("Kick", f"<@{tid}> atildi. Sebep: {reason}", 0xFFAA00))
    else:
        await send_msg(session, msg, embed=embed("Hata", "Kick basarisiz.", 0xFF4444))

async def cmd_mute(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !mute <@kullanici> [sebep]")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    reason = " ".join(args[1:]) if len(args) > 1 else "Sebep belirtilmedi"
    data = load_data()
    mute_role = data.get("guilds", {}).get(gid, {}).get("mute_role")
    if not mute_role:
        await send_msg(session, msg, content="Mute rolu ayarlanmamis.")
        return
    ok = await api_put(session, f"/guilds/{gid}/members/{tid}/roles/{mute_role}")
    if ok:
        await send_msg(session, msg, embed=embed("Mute", f"<@{tid}> susturuldu. Sebep: {reason}", 0xFFAA00))
    else:
        await send_msg(session, msg, embed=embed("Hata", "Mute basarisiz.", 0xFF4444))

async def cmd_warn(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !warn <@kullanici> [sebep]")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    reason = " ".join(args[1:]) if len(args) > 1 else "Sebep belirtilmedi"
    data = load_data()
    warns = data.setdefault("warns", {}).setdefault(gid, {}).setdefault(tid, [])
    warns.append({"sebep": reason, "tarih": datetime.utcnow().isoformat()})
    save_data(data)
    await send_msg(session, msg, embed=embed("Uyari", f"<@{tid}> uyarildi. Sebep: {reason}\nToplam: {len(warns)}", 0xFFAA00))

async def cmd_warnlar(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !warnlar <@kullanici>")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    data = load_data()
    warns = data.get("warns", {}).get(gid, {}).get(tid, [])
    if not warns:
        await send_msg(session, msg, embed=embed("Uyarilar", f"<@{tid}> icin uyari yok.", COLOR_MAIN))
    else:
        desc = "\n".join([f"{i+1}. {w['sebep']} ({w['tarih'][:10]})" for i, w in enumerate(warns)])
        await send_msg(session, msg, embed=embed("Uyarilar", f"<@{tid}> - {len(warns)} uyari:\n\n{desc}", COLOR_MAIN))

async def cmd_warntemizle(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !warntemizle <@kullanici>")
        return
    mm = re.match(r"<@!?(\d+)>", args[0])
    if not mm:
        await send_msg(session, msg, content="Gecerli bir kullanici etiketle.")
        return
    tid = mm.group(1)
    data = load_data()
    data.setdefault("warns", {}).setdefault(gid, {})[tid] = []
    save_data(data)
    await send_msg(session, msg, embed=embed("Temizlendi", f"<@{tid}> icin tum uyarilar silindi.", COLOR_ACC))

async def cmd_hosgeldinayar(session, msg, args):
    gid = msg.get("guild_id")
    cid = msg["channel_id"]
    data = load_data()
    data.setdefault("guilds", {}).setdefault(gid, {})["hosgeldin_kanal"] = cid
    save_data(data)
    await send_msg(session, msg, embed=embed("Hosgeldin Kanali Ayarlandi", "Bu kanal hosgeldin kanali olarak ayarlandi.", COLOR_ACC))

async def cmd_hosgeldinmesaj(session, msg, args):
    gid = msg.get("guild_id")
    if not args:
        await send_msg(session, msg, content="Kullanim: !hosgeldinmesaj <mesaj> ({uye} mention olur)")
        return
    msg_text = " ".join(args)
    data = load_data()
    data.setdefault("guilds", {}).setdefault(gid, {})["hosgeldin_mesaj"] = msg_text
    save_data(data)
    await send_msg(session, msg, embed=embed("Hosgeldin Mesaji Ayarlandi", f"Mesaj: {msg_text}", COLOR_ACC))

async def cmd_hosgeldintest(session, msg):
    gid = msg.get("guild_id")
    await handle_member_join(session, gid, msg["author"])

async def handle_member_join(session, guild_id, user):
    data = load_data()
    g = data.get("guilds", {}).get(guild_id, {})
    kanal = g.get("hosgeldin_kanal")
    if not kanal:
        return
    template = g.get("hosgeldin_mesaj", "Hosgeldin {uye}!")
    mesaj = template.replace("{uye}", f"<@{user['id']}>")
    await send_to(session, guild_id, kanal, embed=embed("Hosgeldin!", mesaj, COLOR_MAIN, footer="Jubbio Bot"))

async def handle_command(session, msg):
    content = msg.get("content") or ""
    if not content.startswith(PREFIX):
        return
    parts = content[len(PREFIX):].split()
    if not parts:
        return
    cmd = parts[0].lower()
    args = parts[1:]
    try:
        if cmd == "ping":
            await cmd_ping(session, msg)
        elif cmd == "sunucu":
            await cmd_sunucu(session, msg)
        elif cmd == "kullanici":
            await cmd_kullanici(session, msg, args)
        elif cmd == "cinsiyet":
            await cmd_cinsiyet(session, msg, args)
        elif cmd == "burc":
            await cmd_burc(session, msg, args)
        elif cmd == "burclar":
            await cmd_burclar(session, msg)
        elif cmd == "ban":
            await cmd_ban(session, msg, args)
        elif cmd == "kick":
            await cmd_kick(session, msg, args)
        elif cmd == "mute":
            await cmd_mute(session, msg, args)
        elif cmd == "warn":
            await cmd_warn(session, msg, args)
        elif cmd == "warnlar":
            await cmd_warnlar(session, msg, args)
        elif cmd == "warntemizle":
            await cmd_warntemizle(session, msg, args)
        elif cmd == "hosgeldinayar":
            await cmd_hosgeldinayar(session, msg, args)
        elif cmd == "hosgeldinmesaj":
            await cmd_hosgeldinmesaj(session, msg, args)
        elif cmd == "hosgeldintest":
            await cmd_hosgeldintest(session, msg)
    except Exception as e:
        print(f"[KOMUT HATASI] {cmd}: {e}")
        await send_msg(session, msg, content=f"Hata: {e}")

heartbeat_interval = None
last_sequence = None

async def heartbeat_loop(ws):
    global heartbeat_interval, last_sequence
    await asyncio.sleep((heartbeat_interval / 1000) * 0.5)
    while True:
        try:
            await ws.send(json.dumps({"op": 1, "d": last_sequence}))
            print("[HEARTBEAT] Gonderildi")
        except Exception as e:
            print(f"[HEARTBEAT ERROR] {e}")
            break
        await asyncio.sleep(heartbeat_interval / 1000)

async def identify(ws):
    await ws.send(json.dumps({
        "op": 2,
        "d": {
            "token": TOKEN,
            "intents": INTENTS,
            "properties": {"$os": "android", "$browser": "jubbio", "$device": "jubbio"}
        }
    }))
    print("[IDENTIFY] Gonderildi")

async def gateway_loop(session):
    global heartbeat_interval, last_sequence
    retry_delay = 5
    while True:
        try:
            print(f"[GATEWAY] Baglaniliyor: {GATEWAY_URL}")
            async with websockets.connect(GATEWAY_URL, ping_interval=None) as ws:
                retry_delay = 5
                hb_task = None
                async for raw in ws:
                    print(f"[RAW] {str(raw)[:200]}")
                    try:
                        data = json.loads(raw)
                    except Exception:
                        continue
                    op = data.get("op")
                    d = data.get("d")
                    t = data.get("t")
                    s = data.get("s")
                    if s is not None:
                        last_sequence = s
                    if op == 10:
                        heartbeat_interval = d["heartbeat_interval"]
                        print(f"[HELLO] Heartbeat: {heartbeat_interval}ms")
                        if hb_task:
                            hb_task.cancel()
                        hb_task = asyncio.create_task(heartbeat_loop(ws))
                        await identify(ws)
                    elif op == 11:
                        print("[ACK]")
                    elif op == 0:
                        if t == "READY":
                            bu = d.get("user") or d.get("application") or {}
                            print(f"[READY] {bu.get('username', 'Bot')} olarak giris yapildi!")
                        elif t == "MESSAGE_CREATE":
                            if d.get("author", {}).get("bot"):
                                continue
                            asyncio.create_task(handle_command(session, d))
                        elif t == "GUILD_MEMBER_ADD":
                            gid = d.get("guild_id")
                            user = d.get("user", {})
                            if gid and user:
                                asyncio.create_task(handle_member_join(session, gid, user))
                    elif op == 9:
                        print("[INVALID SESSION] Yeniden identify...")
                        await asyncio.sleep(3)
                        await identify(ws)
        except Exception as e:
            print(f"[GATEWAY HATASI] {e} - {retry_delay}s sonra tekrar")
        await asyncio.sleep(retry_delay)
        retry_delay = min(retry_delay * 2, 60)

async def main():
    print("[JUBBIO BOT] Baslatiliyor...")
    async with aiohttp.ClientSession() as session:
        await gateway_loop(session)

asyncio.run(main())
