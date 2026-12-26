"""dist/ を ConoHa WING の nexua.tech へ FTPS でアップロードし、公開後の中身を照合する。

安全のための決まり:
- 暗号化（FTPS）と証明書の検証が通らなければ、パスワードを送らずに止まる
- nexua.tech のフォルダだと確認できなければ、何も書き込まずに止まる
- サーバー上のファイルは削除しない（.htaccess や古い assets も残る）
- index.html は最後に置き換える（途中で失敗しても、公開中の画面は前のまま動く）

使い方: python3 scripts/deploy_conoha.py dist
環境変数: FTP_HOST / FTP_USER / FTP_PASSWORD / SITE_URL（FTP_PORT は省略可）
"""
import ftplib
import hashlib
import io
import os
import ssl
import sys
import time
import urllib.request
from pathlib import Path

# FTPアカウントの「接続許可ディレクトリ」の設定により、見える場所が変わるため順に探す
SITE_DIR_CANDIDATES = ["/", "/public_html/nexua.tech"]
SITE_MARKERS = {"index.html", "welcome.html", "tokushoho.html", "assets", "og_card.png"}
TMP_SUFFIX = ".uploading"
CACHE_WAIT_SECONDS = 300  # ConoHa のキャッシュで、トップページの切り替わりが遅れることがある


class FTPS(ftplib.FTP_TLS):
    """データ接続で制御接続のTLSセッションを再利用する（これを必須とするサーバーがあるため）"""

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


def connect():
    context = ssl.create_default_context()
    ftp = FTPS(context=context, timeout=60)
    ftp.connect(os.environ["FTP_HOST"], int(os.environ.get("FTP_PORT", "21")))
    ftp.auth()  # ここで証明書を検証。失敗すれば例外で止まり、パスワードは送られない
    ftp.login(os.environ["FTP_USER"], os.environ["FTP_PASSWORD"])
    ftp.prot_p()
    return ftp


def names(ftp, path):
    try:
        return {n.rstrip("/").rsplit("/", 1)[-1] for n in ftp.nlst(path)}
    except ftplib.error_perm:
        return set()


def find_site_dir(ftp):
    for path in SITE_DIR_CANDIDATES:
        if SITE_MARKERS <= names(ftp, path):
            return path.rstrip("/")
    sys.exit("中止: nexua.tech のフォルダを確認できません。接続許可ディレクトリの設定を確かめてください（何も変更していません）")


def read_remote(ftp, path):
    buf = io.BytesIO()
    try:
        ftp.retrbinary(f"RETR {path}", buf.write)
    except ftplib.error_perm:
        return None
    return buf.getvalue()


def upload_order(rel):
    """assets など → HTML → index.html の順"""
    return (rel == "index.html", rel.endswith(".html"), rel)


def upload(ftp, site_dir, dist, files):
    changed = 0
    for rel in files:
        data = (dist / rel).read_bytes()
        dest = f"{site_dir}/{rel}"
        if read_remote(ftp, dest) == data:
            continue
        parent = rel.rpartition("/")[0]
        if parent and parent not in names(ftp, f"{site_dir}/"):
            ftp.mkd(f"{site_dir}/{parent}")
        # 別名で送り、中身を確かめてから差し替える（壊れたファイルを公開しないため）
        ftp.storbinary(f"STOR {dest}{TMP_SUFFIX}", io.BytesIO(data))
        if read_remote(ftp, dest + TMP_SUFFIX) != data:
            sys.exit(f"中止: {rel} を正しく送れませんでした（公開中のファイルは変更していません）")
        ftp.rename(dest + TMP_SUFFIX, dest)
        print(f"更新: {rel}")
        changed += 1
    print(f"{changed} 件を更新、{len(files) - changed} 件は変更なし")


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "nexua-deploy-check"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def verify(dist, files):
    site = os.environ["SITE_URL"].rstrip("/")
    waiting = {rel: rel for rel in files}
    waiting["（トップページ）"] = ""
    deadline = time.time() + CACHE_WAIT_SECONDS
    while True:
        for label, path in list(waiting.items()):
            expected = (dist / (path or "index.html")).read_bytes()
            try:
                actual = fetch(f"{site}/{path}")
            except OSError as error:
                print(f"取得できません: {label}: {error}")
                continue
            if hashlib.sha256(actual).digest() == hashlib.sha256(expected).digest():
                del waiting[label]
        if not waiting:
            print(f"公開後の照合: {len(files)} 件すべて一致")
            return
        if time.time() > deadline:
            sys.exit("公開中の中身が一致しません: " + ", ".join(waiting))
        time.sleep(15)


def main():
    dist = Path(sys.argv[1])
    files = sorted((p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()), key=upload_order)
    if "index.html" not in files:
        sys.exit("中止: index.html がありません。先に npm run build を実行してください")
    ftp = connect()
    try:
        site_dir = find_site_dir(ftp)
        upload(ftp, site_dir, dist, files)
    finally:
        ftp.close()
    verify(dist, files)


if __name__ == "__main__":
    main()
