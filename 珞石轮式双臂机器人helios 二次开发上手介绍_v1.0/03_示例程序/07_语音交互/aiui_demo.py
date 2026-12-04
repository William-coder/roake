# -*- coding: utf-8 -*-
"""
科大讯飞 AIUI 语音交互 Demo（轮式机器人 Orin 上手参考）

交互主流程（DATA_TYPE="audio" 时，按代码顺序阅读）：
  ① 开始录音 ………… `_record_alsa_mono_chunks()` / `arecord`
  ② 上传录音到平台 …… `audio_req()` 里 `ws.send(...)` 分帧发送
  ③ 等待平台回传 ……… `on_message()`：WebSocket 回调收识别/语义/TTS
  ④ 播放平台回传语音 … `_feed_tts_to_aplay()` / `aplay` 播 TTS 音频

使用前：
1. 打开 https://aiui.xfyun.cn/app 注册并创建应用，填写下方 APPID / API_KEY / API_SECRET
2. 按手册第 8 章查询 ALSA 设备，修改 ALSA_DEVICE
3. pip3 install websocket-client
4. Orin 需能访问公网

平台文档：https://aiui-doc.xf-yun.com/project-1/doc-584/
"""

from __future__ import annotations

import _thread as thread
import base64
import hashlib
import hmac
import json
import subprocess
import time
import traceback
from datetime import datetime
from time import mktime
from urllib.parse import urlencode, urlparse
from wsgiref.handlers import format_date_time

import websocket

# ========== 必填：AIUI 应用参数 ==========
URL = "wss://aiui.xf-yun.com/v3/aiint/sos"
APPID = ""
API_KEY = ""
API_SECRET = ""

SN = "test-sn"
SCENE = "main_box"
VCN = "x4_lingfeizhe_oral"

# 请求类型：text / audio
DATA_TYPE = "audio"

# 仅当 ALSA_DEVICE 为空时，从该 pcm 文件读取（16k/16bit/mono raw）
AUDIO_PATH = "./weather.pcm"

# ALSA 设备（与 arecord -D / aplay -D 一致）
# 推荐：plughw:CARD=E3,DEV=0（按声卡名，较稳定）
# 也可：plughw:2,0（按卡号，重启/插拔后可能变化）
# 置为 "" 则读 AUDIO_PATH，且不通过 aplay 播放 TTS
ALSA_DEVICE = "plughw:CARD=E3,DEV=0"
ALSA_RECORD_DURATION_SEC = 5

QUESTION = "你是谁，明天下雨吗"

# 16k 16bit 单声道：每 40ms 发送 1280 字节
FRAME_SIZE = 1280
SLEEP_INTERVAL = 0.04


def s16le_stereo_to_mono(stereo_pcm: bytes) -> bytes:
    """双声道 S16_LE 下混为单声道（与上行 payload channels:1 一致）。"""
    out = bytearray(len(stereo_pcm) // 2)
    j = 0
    for i in range(0, len(stereo_pcm), 4):
        if i + 4 > len(stereo_pcm):
            break
        left = int.from_bytes(stereo_pcm[i : i + 2], "little", signed=True)
        right = int.from_bytes(stereo_pcm[i + 2 : i + 4], "little", signed=True)
        mid = (left + right) // 2
        out[j : j + 2] = mid.to_bytes(2, "little", signed=True)
        j += 2
    return bytes(out[:j])


class AIUIV3WsClient(object):
    def __init__(self):
        self.handshake = self.assemble_auth_url(URL)
        self.ws = None
        self._aplay_proc = None

    def assemble_auth_url(self, base_url: str) -> str:
        host = urlparse(base_url).netloc
        path = urlparse(base_url).path
        date = format_date_time(mktime(datetime.now().timetuple()))
        signature_origin = "host: " + host + "\n"
        signature_origin += "date: " + date + "\n"
        signature_origin += "GET " + path + " HTTP/1.1"
        signature_sha = hmac.new(
            API_SECRET.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()
        signature_sha_b64 = base64.b64encode(signature_sha).decode("utf-8")
        authorization_origin = (
            f'api_key="{API_KEY}", algorithm="hmac-sha256", '
            f'headers="host date request-line", signature="{signature_sha_b64}"'
        )
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")
        return base_url + "?" + urlencode(
            {"host": host, "date": date, "authorization": authorization}
        )

    def on_open(self, ws):
        # WebSocket 握手成功后，在子线程里启动业务：录音 → 上传 →（本线程/回调）等待回传 → 播放
        print("### ws connect open")
        self.ws = ws
        thread.start_new_thread(self.run, ())

    def run(self):
        if DATA_TYPE == "text":
            # 文本联调：跳过录音，直接发文字到平台，随后同样走 on_message 等待回传并播放 TTS
            self.text_req()
        elif DATA_TYPE == "audio":
            # 语音交互主路径：①录音 → ②上传（上传结束后进入等待回传）
            self.audio_req()

    def text_req(self):
        payload = {
            "header": {
                "appid": APPID,
                "sn": SN,
                "stmid": "text-1",
                "status": 3,
                "scene": SCENE,
                "interact_mode": "oneshot",
            },
            "parameter": {
                "nlp": {
                    "nlp": {"compress": "raw", "format": "json", "encoding": "utf8"},
                    "new_session": True,
                },
                "tts": {
                    "vcn": VCN,
                    "tts": {
                        "channels": 1,
                        "bit_depth": 16,
                        "sample_rate": 16000,
                        "encoding": "raw",
                    },
                },
            },
            "payload": {
                "text": {
                    "compress": "raw",
                    "format": "plain",
                    "text": base64.b64encode(QUESTION.encode("utf-8")).decode("utf-8"),
                    "encoding": "utf8",
                    "status": 3,
                }
            },
        }
        # 【上传】文本模式下：把提问文本一次性发给 AIUI 平台
        print("[② 上传] 发送文本请求到 AIUI，随后等待平台回传…")
        self.ws.send(json.dumps(payload))
        # 【等待回传】发送后不主动阻塞；平台结果由 on_message 异步回调接收
        print("[③ 等待回传] 已进入等待，结果在 on_message() 中处理")

    def audio_req(self):
        # ---------- ① 开始录音（或读本地 pcm）----------
        if ALSA_DEVICE:
            # 真正开始调用麦克风录音：见 _record_alsa_mono_chunks()
            chunks = self._record_alsa_mono_chunks()
        else:
            print("[① 录音] ALSA_DEVICE 为空，改读本地文件:", AUDIO_PATH)
            chunks = self._read_pcm_file_chunks(AUDIO_PATH)

        if not chunks:
            print("无音频数据可发送，请检查麦克风/文件路径")
            self.ws.close()
            return

        # ---------- ② 开始将录音上传到 AIUI 平台 ----------
        # 按帧通过 WebSocket 发送；status: 0=首帧, 1=中间帧, 2=尾帧
        print("[② 上传] 开始分帧上传录音到 AIUI，共", len(chunks), "帧")
        n_frames = len(chunks)
        for idx, data in enumerate(chunks):
            if n_frames == 1:
                status = 2
            elif idx == 0:
                status = 0
            elif idx == n_frames - 1:
                status = 2
            else:
                status = 1
            # 关键上传动作：ws.send → 云端
            self.ws.send(self.gen_audio_req(data, status))
            time.sleep(SLEEP_INTERVAL)

        # ---------- ③ 等待平台回传 ----------
        # 上传结束后本函数返回；识别文本 / 语义 / TTS 音频均由 on_message() 异步接收
        print("[③ 等待回传] 录音已全部上传，等待 AIUI 回传识别/语义/TTS（见 on_message）")

    def _record_alsa_mono_chunks(self):
        """① 开始录音：用 arecord 从 ALSA 设备采集，再下混为单声道分帧。"""
        stereo_frame = FRAME_SIZE * 2
        cmd = [
            "arecord",
            "-D",
            ALSA_DEVICE,
            "-f",
            "S16_LE",
            "-r",
            "16000",
            "-c",
            "2",
            "-t",
            "raw",
            "-d",
            str(ALSA_RECORD_DURATION_SEC),
            "-",
        ]
        # 【录音开始】此处拉起 arecord，阻塞采集 ALSA_RECORD_DURATION_SEC 秒
        print("[① 录音] 开始录音（请对着麦克风说话）:", " ".join(cmd))
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        raw, err = proc.communicate()
        # 【录音结束】arecord 退出后，raw 即为采集到的双声道 PCM
        print("[① 录音] 录音结束，原始字节数:", len(raw))
        if err:
            print("arecord:", err.decode(errors="replace"))

        frames = [
            raw[i * stereo_frame : (i + 1) * stereo_frame]
            for i in range(len(raw) // stereo_frame)
        ]
        rem = len(raw) % stereo_frame
        if rem:
            frames.append(raw[-rem:] + b"\x00" * (stereo_frame - rem))
        return [s16le_stereo_to_mono(frame) for frame in frames]

    def _read_pcm_file_chunks(self, path: str):
        with open(path, "rb") as f:
            content = f.read()
        return [content[i : i + FRAME_SIZE] for i in range(0, len(content), FRAME_SIZE)]

    def gen_audio_req(self, data, status):
        """组装单帧音频上传报文（供 audio_req 中 ws.send 使用）。"""
        payload = {
            "header": {
                "appid": APPID,
                "sn": SN,
                "stmid": "audio-1",
                "status": status,
                "scene": SCENE,
                "interact_mode": "continuous",
            },
            "parameter": {
                "nlp": {
                    "nlp": {"compress": "raw", "format": "json", "encoding": "utf8"},
                    "new_session": True,
                },
                "tts": {
                    "vcn": VCN,
                    "tts": {
                        "channels": 1,
                        "bit_depth": 16,
                        "sample_rate": 16000,
                        "encoding": "raw",
                    },
                },
            },
            "payload": {
                "audio": {
                    "encoding": "raw",
                    "sample_rate": 16000,
                    "channels": 1,
                    "bit_depth": 16,
                    "status": status,
                    "audio": base64.b64encode(data).decode(),
                }
            },
        }
        return json.dumps(payload)

    def _feed_tts_to_aplay(self, audio_bytes, encoding):
        """④ 播放平台回传的 TTS：把 PCM 写入 aplay 标准输入，从扬声器播出。"""
        if (not ALSA_DEVICE) or encoding != "raw":
            return
        # 【播放开始】首次收到 TTS 时启动 aplay；后续分片继续写入同一进程
        if self._aplay_proc is None or self._aplay_proc.poll() is not None:
            print("[④ 播放] 启动 aplay，开始播放平台回传的 TTS 语音")
            self._aplay_proc = subprocess.Popen(
                [
                    "aplay",
                    "-D",
                    ALSA_DEVICE,
                    "-f",
                    "S16_LE",
                    "-r",
                    "16000",
                    "-c",
                    "1",
                    "-t",
                    "raw",
                    "-",
                ],
                stdin=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        try:
            # 将本段 TTS PCM 推入扬声器播放管道
            self._aplay_proc.stdin.write(audio_bytes)
            self._aplay_proc.stdin.flush()
        except (BrokenPipeError, OSError):
            pass

    def _close_aplay(self):
        # 连接关闭时收尾 aplay（④ 播放结束）
        proc = self._aplay_proc
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
        self._aplay_proc = None
        print("[④ 播放] aplay 已结束")

    def on_message(self, ws, message):
        """
        【③ 等待平台回传】WebSocket 消息回调。
        上传完成后，平台异步推送：识别(iat) / 语义(nlp) / 技能 / TTS 音频。
        TTS 音频到达后进入 【④ 播放】。
        """
        try:
            data = json.loads(message)
            header = data["header"]
            if header.get("code", 0) != 0:
                print("请求错误：", header.get("code"), json.dumps(data, ensure_ascii=False))
                ws.close()
                return

            sid = header.get("sid", "sid")
            payload = data.get("payload", {})

            # 平台回传：听写识别文本
            if "iat" in payload:
                iat = payload["iat"]
                text = base64.b64decode(iat["text"]).decode("utf-8")
                print(
                    "[③ 回传] 识别结果，seq：",
                    iat.get("seq"),
                    "，status：",
                    iat.get("status"),
                    "，",
                    self.parse_iat_result(text),
                )
            # 平台回传：语义理解结果
            if "nlp" in payload:
                nlp = payload["nlp"]
                text = base64.b64decode(nlp["text"]).decode("utf-8")
                print(
                    "[③ 回传] 语义结果 seq：",
                    nlp.get("seq"),
                    "，status：",
                    nlp.get("status"),
                    "，nlp.text:",
                    text,
                )
            # 平台回传：TTS 合成语音 → 落盘 + 【④ 播放】
            if "tts" in payload:
                audio_b64 = payload["tts"].get("audio")
                if audio_b64:
                    enc = payload["tts"].get("encoding", "raw")
                    audio_bytes = base64.b64decode(audio_b64)
                    print("[③ 回传] TTS 音频:", len(audio_bytes), "字节 → 交由 aplay 播放")
                    with open(sid + "." + self.get_suffix(enc), "ab") as f:
                        f.write(audio_bytes)
                    # ---------- ④ 播放平台回传的语音 ----------
                    self._feed_tts_to_aplay(audio_bytes, enc)
            if "cbm_semantic" in payload:
                text = base64.b64decode(payload["cbm_semantic"]["text"]).decode("utf-8")
                print("[③ 回传] 技能结果：", text)

            # header.status==2 表示本轮会话结束，关闭连接（随后 on_close 会结束播放进程）
            if header.get("status") == 2:
                print("[③ 回传] 平台本轮会话结束 (header.status=2)，关闭 WebSocket")
                ws.close()
        except Exception:
            traceback.print_exc()

    def parse_iat_result(self, iat_res):
        try:
            obj = json.loads(iat_res)
            words = []
            for ws_item in obj.get("text", {}).get("ws", []):
                for cw in ws_item.get("cw", []):
                    words.append(cw.get("w", ""))
            return "".join(words) if words else iat_res
        except Exception:
            return iat_res

    def get_suffix(self, encoding):
        if encoding == "raw":
            return "pcm"
        if encoding == "lame":
            return "mp3"
        return "unknown"

    def on_error(self, ws, error):
        print("### connection error:", str(error))
        ws.close()

    def on_close(self, ws, close_status_code, close_msg):
        self._close_aplay()
        print("### connection is closed ###, close code:", close_status_code)

    def start(self):
        if not APPID or not API_KEY or not API_SECRET:
            raise RuntimeError("请先填写 APPID / API_KEY / API_SECRET")
        # run_forever：建立连接后触发 on_open；之后平台消息由 on_message 回调
        self.ws = websocket.WebSocketApp(
            self.handshake,
            on_open=self.on_open,
            on_message=self.on_message,  # ③ 等待/接收平台回传
            on_error=self.on_error,
            on_close=self.on_close,
        )
        self.ws.run_forever()


if __name__ == "__main__":
    # 入口：连接 AIUI →（①录音 → ②上传 → ③等回传 → ④播放）
    AIUIV3WsClient().start()

