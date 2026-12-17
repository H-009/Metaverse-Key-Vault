#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MMDBC1.py — MDBC 1 容器（精简版 / 单返回值 / 工具函数全在类内）

格式（定长位置寻址，无 TLV）:
    0x00  4B  magic = b"MDBC"
    0x04  1B  ver   = 0x01
    0x05  1B  ctype 0=JSON 1=TEXT     （仅这两种，均 4 字节标识）
    0x06  1B  name_len
    0x07  N   name (utf-8)
    0x07+N 16B iv
    0x17+N ... ciphertext (AES-256-CBC + PKCS7)

返回值约定:
    · 所有方法只返回一个值，出错一律 None（不抛异常）。
    · open / new 成功返实例，失败返 None；原因看 m.err / MDBC1.last_err。
    · 能提前避免的错误请调用前自己挡，传错直接 None。

所有工具函数都是 MDBC1 的静态方法（无模块级函数）：
    MDBC1.key(pw) / encrypt / decrypt / norm_name / write_atomic / ctype_name_of
"""
import os
import hashlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding

MAGIC = b"MDBC"
VERSION = 0x01
IV_LEN = 16
HEAD = 7                      # magic+ver+ctype+name_len
NAME_MAX = 255
# 只保留两种内容类型；对外是 4 字母名字，对内是 1 字节编号
CTYPE = {"JSON": 0, "TEXT": 1}
CTYPE_NAME = {0: "JSON", 1: "TEXT"}


class MDBC1:
    """一个实例 = 一个已打开的 MDBC 1 文件。失败返回 None，原因看 .err。"""

    last_err = None           # 类级：open/new 失败返 None 时查这里

    # ══ 工具函数（全部收进类里，均为静态方法）══════════
    @staticmethod
    def key(pw):
        """口令 -> 32B 密钥（SHA-256）。"""
        if isinstance(pw, str):
            pw = pw.encode("utf-8")
        return hashlib.sha256(pw).digest()

    @staticmethod
    def encrypt(key, iv, plain):
        """AES-256-CBC + PKCS7 加密。"""
        p = padding.PKCS7(128).padder()
        data = p.update(plain) + p.finalize()
        c = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        return c.update(data) + c.finalize()

    @staticmethod
    def decrypt(key, iv, ct):
        """AES-256-CBC + PKCS7 解密。"""
        c = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        pad = c.update(ct) + c.finalize()
        u = padding.PKCS7(128).unpadder()
        return u.update(pad) + u.finalize()

    @staticmethod
    def norm_name(name):
        """归一 name 为 bytes；非法返回 None。"""
        if isinstance(name, str):
            name = name.encode("utf-8")
        if not isinstance(name, (bytes, bytearray)):
            return None
        if len(name) > NAME_MAX:
            return None
        return bytes(name)

    @staticmethod
    def ctype_name_of(ctype):
        """编号 -> 4 字母名字；未知返 None。"""
        return CTYPE_NAME.get(int(ctype) & 0xFF)

    @staticmethod
    def write_atomic(path, blob):
        """同目录临时文件 + fsync + os.replace。成功 True，失败 False。"""
        d = os.path.dirname(os.path.abspath(path)) or "."
        tmp = os.path.join(d, ".%s.%d.tmp" % (os.path.basename(path), os.getpid()))
        try:
            with open(tmp, "wb") as f:
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
            if os.path.exists(path):
                try:
                    os.replace(path, path + ".bak")
                except OSError:
                    pass
            os.replace(tmp, path)
            return True
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            return False

    # ══ 实例 ════════════════════════════════════
    def __init__(self):
        self._raw = None
        self._name = b"StrongBox"
        self._ctype = CTYPE["TEXT"]
        self._path = None
        self._closed = True
        self._dirty = False
        self._err = None

    def _fail(self, msg):
        self._err = msg
        MDBC1.last_err = msg
        return None

    # ── 打开 / 新建 ──────────────────────────────
    @classmethod
    def open(cls, path, pw):
        """读盘 + 解密。成功返实例，失败返 None（原因看 MDBC1.last_err）。"""
        self = cls()
        if pw is None:
            return self._fail("需要 password")
        try:
            with open(path, "rb") as f:
                blob = f.read()
        except OSError as e:
            return self._fail("读取失败：%s" % e)
        if self._load(blob, pw) is None:
            return None
        self._path = path
        self._dirty = False
        return self

    @classmethod
    def new(cls, raw=b"", name=b"StrongBox", ctype=CTYPE["TEXT"]):
        """新建（不落盘）。ctype 可传编号或 'JSON'/'TEXT'。"""
        self = cls()
        if isinstance(raw, str):
            return self._fail("raw 必须是 bytes")
        nb = MDBC1.norm_name(name)
        if nb is None:
            return self._fail("name 非法或超过 255 字节")
        if isinstance(ctype, str):
            if ctype not in CTYPE:
                return self._fail("ctype 只支持 JSON/TEXT")
            ctype = CTYPE[ctype]
        if int(ctype) & 0xFF not in CTYPE_NAME:
            return self._fail("ctype 只支持 0=JSON 1=TEXT")
        self._raw = bytes(raw)
        self._name = nb
        self._ctype = int(ctype) & 0xFF
        self._closed = False
        self._dirty = True
        return self

    def _load(self, blob, pw):
        """解析头 + 解密，填入 self。成功返 self，失败 None。"""
        if len(blob) < HEAD or blob[:4] != MAGIC:
            return self._fail("不是 MDBC 文件")
        if blob[4] != VERSION:
            return self._fail("版本不支持：%s" % blob[4])
        if blob[5] not in CTYPE_NAME:
            return self._fail("ctype 不支持：%s" % blob[5])
        nlen = blob[6]
        o_iv = HEAD + nlen
        o_body = o_iv + IV_LEN
        if len(blob) < o_body:
            return self._fail("文件头截断")
        iv = blob[o_iv:o_body]
        ct = blob[o_body:]
        if len(ct) == 0 or len(ct) % 16 != 0:
            return self._fail("密文长度非法")
        try:
            raw = MDBC1.decrypt(MDBC1.key(pw), iv, ct)
        except Exception:
            return self._fail("解密失败（口令错或文件损坏）")
        self._name = blob[HEAD:o_iv]
        self._ctype = blob[5]
        self._raw = raw
        self._closed = False
        self._err = None
        return self

    # ── 属性 ────────────────────────────────────
    @property
    def raw(self):
        return None if self._closed else self._raw

    @property
    def name(self):
        return None if self._closed else self._name

    @property
    def ctype(self):
        return None if self._closed else self._ctype

    @property
    def ctype_name(self):
        return None if self._closed else MDBC1.ctype_name_of(self._ctype)

    @property
    def path(self):
        return None if self._closed else self._path

    @property
    def dirty(self):
        return False if self._closed else self._dirty

    @property
    def closed(self):
        return self._closed

    @property
    def err(self):
        return self._err

    def __len__(self):
        return 0 if self._closed else len(self._raw)

    def __repr__(self):
        if self._closed:
            return "<MDBC1 closed>"
        return "<MDBC1 %r ctype=%s raw=%dB dirty=%s>" % (
            self._name, self.ctype_name, len(self._raw), self._dirty)

    # ── 修改（链式，返回 self） ───────────────────
    def set(self, raw):
        if not self._closed and not isinstance(raw, str):
            self._raw = bytes(raw)
            self._dirty = True
        return self

    def rename(self, name):
        nb = MDBC1.norm_name(name) if not self._closed else None
        if nb is not None:
            self._name = nb
            self._dirty = True
        return self

    def set_ctype(self, ctype):
        if self._closed:
            return self
        if isinstance(ctype, str):
            if ctype not in CTYPE:
                return self
            ctype = CTYPE[ctype]
        if int(ctype) & 0xFF in CTYPE_NAME:
            self._ctype = int(ctype) & 0xFF
            self._dirty = True
        return self

    def bind(self, path):
        if not self._closed:
            self._path = path
        return self

    # ── 落盘 / 导出 ─────────────────────────────
    def to_bytes(self, pw):
        """封成 MDBC 1 文件字节。失败返 None。"""
        if self._closed:
            return self._fail("实例已关闭")
        if pw is None:
            return self._fail("需要 password")
        try:
            iv = os.urandom(IV_LEN)
            ct = MDBC1.encrypt(MDBC1.key(pw), iv, self._raw)
        except Exception as e:
            return self._fail("加密失败：%s" % e)
        self._err = None
        return MAGIC + bytes([VERSION, self._ctype, len(self._name)]) \
            + self._name + iv + ct

    def save(self, pw=None, path=None):
        """加密并原子写回。成功返路径，失败 None。"""
        if self._closed:
            return self._fail("实例已关闭")
        p = path or self._path
        if not p:
            return self._fail("未绑定路径")
        if pw is None:
            return self._fail("需要 password")
        blob = self.to_bytes(pw)
        if blob is None:
            return None
        if not MDBC1.write_atomic(p, blob):
            return self._fail("写入失败")
        self._path = p
        self._dirty = False
        self._err = None
        return p

    def reload(self, pw=None):
        """从磁盘重读，丢弃内存改动。成功返 self，失败 None。"""
        if self._closed:
            return self._fail("实例已关闭")
        if not self._path:
            return self._fail("未绑定路径")
        if pw is None:
            return self._fail("需要 password")
        try:
            with open(self._path, "rb") as f:
                blob = f.read()
        except OSError as e:
            return self._fail("读取失败：%s" % e)
        return self._load(blob, pw)

    def close(self):
        """作废实例。幂等。"""
        self._raw = None
        self._name = None
        self._ctype = None
        self._path = None
        self._dirty = False
        self._closed = True
        return None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
        return False



P, PW = "demo.mdbc", "pw123"
for f in (P, P + ".bak", "demo2.mdbc", "demo2.mdbc.bak"):
    if os.path.exists(f):
        os.remove(f)

print("=" * 52, "\n0) 工具函数都在类里（静态方法，不用实例化）")
print("   key       :", MDBC1.key(PW).hex()[:16], "...")
blob = MDBC1.encrypt(MDBC1.key(PW), b"\x00" * 16, b"abc")
print("   encrypt   :", len(blob), "B")
print("   decrypt   :", MDBC1.decrypt(MDBC1.key(PW), b"\x00" * 16, blob))
print("   norm_name :", MDBC1.norm_name("盒"), MDBC1.norm_name("x" * 256))
print("   ctype名   :", MDBC1.ctype_name_of(0), MDBC1.ctype_name_of(1),
      MDBC1.ctype_name_of(9))

print("=" * 52, "\n1) 新建 -> 链式改 -> 保存（单返回值）")
m = MDBC1.new(b"hello", "Box", "TEXT")          # ctype 可传 4 字母名
print("   new :", m)
p = m.bind(P).set(b"world").rename("NewBox").save(PW)
print("   save:", p, "| dirty:", m.dirty, "| ctype_name:", m.ctype_name)
m.close()
print("   closed:", m, "| raw:", m.raw)

print("=" * 52, "\n2) 打开 -> 读")
m = MDBC1.open(P, PW)
print("   raw=%r name=%r ctype=%s len=%d" % (m.raw, m.name, m.ctype, len(m)))

print("=" * 52, "\n3) 改内存 -> 存 -> reload 丢弃改动（ctype 限 JSON/TEXT）")
m.set(b"changed").rename("Renamed").set_ctype("JSON")
print("   dirty:", m.dirty, "| ctype_name:", m.ctype_name)
m.save(PW)
m.set(b"junk")
m.reload(PW)
print("   reload 后 raw=%r | ctype=%s" % (m.raw, m.ctype_name))
m.set_ctype("XML")                               # 非法：静默忽略
print("   set_ctype('XML') 被忽略 ->", m.ctype_name)
m.close()

print("=" * 52, "\n4) 口令错 -> None，原因看 MDBC1.last_err")
bad = MDBC1.open(P, "wrong")
print("   返回:", bad, "| last_err:", MDBC1.last_err)

print("=" * 52, "\n5) 坏文件 / 坏 ctype")
open("junk.mdbc", "wb").write(b"NOTMDBC........")
print("   坏magic :", MDBC1.open("junk.mdbc", PW), "|", MDBC1.last_err)
os.remove("junk.mdbc")
open("bad.mdbc", "wb").write(b"MDBC\x01\x07\x02A" + b"\x00" * 32)
print("   ctype=7 :", MDBC1.open("bad.mdbc", PW), "|", MDBC1.last_err)
os.remove("bad.mdbc")

print("=" * 52, "\n6) to_bytes 导出（不落盘）")
b = MDBC1.new(b"in-mem", "Mem", "JSON").to_bytes(PW)
print("   前4字节:", b[:4], "| 头:", b[4], b[5], b[6], "| 总长:", len(b))

print("=" * 52, "\n7) with")
mm = MDBC1.new(b"hi", "T")
with mm.bind("demo2.mdbc") as ctx:
    ctx.save(PW)
    print("   inside:", ctx)
print("   after with:", mm)

print("=" * 52, "\n8) 可提前避免的错误 -> None")
print("   pw=None     :", MDBC1.open(P, None), "|", MDBC1.last_err)
print("   未绑定 save :", MDBC1.new(b"x").save(PW))
print("   raw=str     :", MDBC1.new("not bytes"))
print("   ctype=XML   :", MDBC1.new(b"x", "N", "XML"))
print("   name 256B   :", MDBC1.new(b"x", "y" * 256))
z = MDBC1.new(b"y")
z.close()
print("   关闭后 save :", z.save(PW), "|", z.err)

print("=" * 52, "\n清理")
for f in (P, P + ".bak", "demo2.mdbc", "demo2.mdbc.bak"):
    if os.path.exists(f):
        os.remove(f)
print("   OK")
