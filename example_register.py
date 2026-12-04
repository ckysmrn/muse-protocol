"""Contoh alur pendaftaran lengkap + penukaran kode. Sebelum menjalankan, isi config.json (lihat config.example.json)."""

import json
import os
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from musepy import caa, falco
from musepy.client import MuseClient, MuseError, random_dob


def load_config(path="config.json"):
    if not os.path.exists(path):
        raise SystemExit(f"File konfigurasi {path} tidak ditemukan, salin dari config.example.json lalu isi")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    cfg = load_config()

    email = cfg["email"]
    proxy = cfg.get("proxy") or None
    invite_code = cfg.get("invite_code") or ""
    otp_file = cfg.get("otp_file")  # Opsional: baca kode verifikasi saat ini dari file

    c = MuseClient(proxy=proxy, impersonate=cfg.get("impersonate", "chrome131"),
                   lang=cfg.get("lang", "ja"))

    print(f"[1] Membuka beranda  {email}")
    c.open_home()

    print("[2] Memulai ulang alur pendaftaran")
    c.restart()

    # ---- Pelaporan funnel opsional ----
    funnel = caa.Caa(c.fp, c.lang)
    if cfg.get("send_caa", True):
        funnel.page_shown(c.s)
        time.sleep(2)
        funnel.focus(c.s)
        time.sleep(0.5)
        funnel.continue_clicked(c.s)
        funnel.registration_start(c.s)

    print("[3] Mengirim kode verifikasi")
    c.send_otp(email)

    code = otp_file and open(otp_file).read().strip() or input("Masukkan kode verifikasi 6 digit yang diterima: ").strip()

    if cfg.get("send_caa", True):
        funnel.otp_typed(c.s)

    print("[4] Memverifikasi kode verifikasi")
    c.confirm_otp(code)

    first = cfg.get("first_name") or "Saburo"    # Nama depan
    last = cfg.get("last_name") or "Kondo"      # Nama belakang
    dob = cfg.get("date_of_birth") or random_dob()

    if cfg.get("send_caa", True):
        funnel.otp_success(c.s)
        funnel.birthday_start(c.s)
        time.sleep(3)
        funnel.birthday_next(c.s)

    print(f"[5] Menyelesaikan pendaftaran  {last} {first}  {dob}")
    data = c.register_completion(dob, first, last)
    uid = (data.get("auth_meta_session") or {}).get("frl_account_id")
    print(f"    account_id = {uid}")

    if cfg.get("send_caa", True):
        funnel.create_success(c.s, uid)
        funnel.login_success(c.s, uid)

    # ---- Pelaporan falco (opsional) ----
    if cfg.get("send_falco", True):
        falco.send(c.s, c.fp, c.lang, str(uuid.uuid4()), [
            falco.perf("https://muse.ai/"),
            falco.interaction("https://muse.ai/", "page_load", "main_app", "page_load"),
        ])

    print("[6] Mengaktifkan sesi (accept-tos)")
    for _ in range(2):
        c.accept_tos()
        if c.is_live():
            break
        time.sleep(1.2)
    print(f"    invite = {'200 Akun aktif' if c.is_live() else '401/403 Tanpa izin hatch'}")

    print("[7] Membangunkan VM")
    vm = c.wake_vm()
    print(f"    vm_id = {vm}")

    c.stateful_sharing()

    print(f"[8] Menukarkan kode undangan  {invite_code or '(belum dikonfigurasi)'}")
    if invite_code:
        ok, reason = c.redeem(invite_code)
        print(f"    redeem = {ok} / {reason}")
        if ok:
            own = c.scratch_code()
            print(f"[9] Kode undangan saya = {own}")
        else:
            print(f"    Pemetaan alasan gagal: already_redeemed=akun ini sudah memakai kode  "
                  f"used_up=kode sudah mencapai batas penggunaan  invalid=kode tidak ada")
    else:
        print("    Lewati penukaran")

    sess = c.session_cookie()
    print(f"\nPanjang hatch_sess = {len(sess or '')}")
    c.close()


if __name__ == "__main__":
    try:
        main()
    except MuseError as e:
        print(f"Protokol gagal: {e}")
        sys.exit(1)
