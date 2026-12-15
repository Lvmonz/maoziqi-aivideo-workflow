#!/usr/bin/env python3
"""
RunningHub (rhTV Canvas Streamable-HTTP MCP + OAuth 2.1 PKCE + OpenAPI v2) Core Client.

Decoupled from the Maoziqi creative Skill RSI loop:
- Pure Python 3.10+ RFC 9562 UUIDv7 generator (no Python 3.14 lock-in)
- Standard OAuth 2.1 PKCE (`S256`) + RFC 7591 Dynamic Client Registration for `rhTV` Canvas MCP
- Automatic OAuth refresh_token renewal & `0600` local credential storage (`~/.config/rh/`)
- Streamable HTTP MCP JSON-RPC 2.0 client (supports both `application/json` and `text/event-stream` SSE replies)
- RunningHub OpenAPI `/uc/openapi/accountStatus` verification & media download client
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import re
import secrets
import socket
import stat
import threading
import time
import urllib.parse
import uuid
import webbrowser
from pathlib import Path
from typing import Any

import httpx

API_HOST = os.environ.get("RUNNINGHUB_API_HOST", "https://www.runninghub.cn").rstrip("/")
CANVAS_MCP_URL = os.environ.get("RUNNINGHUB_CANVAS_MCP_URL", f"{API_HOST}/canvas-api/v1/mcp")
OAUTH_DISCOVERY_URL = f"{API_HOST}/.well-known/oauth-authorization-server/canvas-api/v1/mcp"
OAUTH_REGISTER_URL = f"{API_HOST}/canvas-api/v1/oauth/register"
OAUTH_AUTHORIZE_URL = f"{API_HOST}/canvas-api/v1/oauth/authorize"
OAUTH_TOKEN_URL = f"{API_HOST}/canvas-api/v1/oauth/token"
OAUTH_REVOKE_URL = f"{API_HOST}/canvas-api/v1/oauth/revoke"
OPENAPI_BASE_URL = f"{API_HOST}/openapi/v2"
ACCOUNT_STATUS_URL = f"{API_HOST}/uc/openapi/accountStatus"

DEFAULT_SCOPES = "canvas:read canvas:edit canvas:create canvas:run canvas:cancel"

ENV_CANVAS_TOKEN = "RUNNINGHUB_CANVAS_TOKEN"
ENV_API_KEY = "RUNNINGHUB_API_KEY"

_SECRET_PATTERNS = (
    re.compile(r"(api[_-]?[kK]ey=)[^&\s\"']+"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/-]+=*"),
    re.compile(r'("(?:access_token|refresh_token|api_key|apikey)"\s*:\s*")[^"]+(")'),
)


class RhPlatformError(RuntimeError):
    """Structured error raised by RunningHub platform operations."""

    def __init__(self, code: str, message: str, details: Any = None):
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.raw_message = message
        self.details = details


def mask_secret(text: str) -> str:
    masked = str(text)
    masked = _SECRET_PATTERNS[0].sub(r"\1****", masked)
    masked = _SECRET_PATTERNS[1].sub(r"\1****", masked)
    masked = _SECRET_PATTERNS[2].sub(r"\1****\2", masked)
    return masked


def uuid7_str() -> str:
    """RFC 9562 UUIDv7 string compatible with Python 3.10 through 3.14+."""
    if hasattr(uuid, "uuid7"):
        return str(uuid.uuid7())  # type: ignore[attr-defined]
    ts_ms = int(time.time() * 1000) & ((1 << 48) - 1)
    rand_a = secrets.randbits(12)
    rand_b = secrets.randbits(62)
    val = (ts_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b
    return str(uuid.UUID(int=val))


def rh_config_dir() -> Path:
    override = os.environ.get("RH_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "rh"


def oauth_token_path() -> Path:
    return rh_config_dir() / "canvas_oauth.json"


def openapi_config_path() -> Path:
    return rh_config_dir() / "config.toml"


def _write_private_file(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if os.name != "nt":
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
    return path


def save_oauth_record(record: dict[str, Any]) -> Path:
    out = dict(record)
    out.setdefault("saved_at", int(time.time()))
    if "expires_in" in out and "expires_at" not in out:
        try:
            out["expires_at"] = int(time.time()) + int(out["expires_in"])
        except (TypeError, ValueError):
            pass
    return _write_private_file(oauth_token_path(), json.dumps(out, ensure_ascii=False, indent=2) + "\n")


def load_oauth_record() -> dict[str, Any]:
    p = oauth_token_path()
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_openapi_key(api_key: str) -> Path:
    cleaned = api_key.strip()
    if not cleaned:
        raise RhPlatformError("INVALID_KEY", "API Key 不能为空。")
    p = openapi_config_path()
    existing: dict[str, Any] = {}
    if p.is_file():
        try:
            import tomllib
            existing = tomllib.loads(p.read_text(encoding="utf-8"))
        except Exception:
            existing = {}
    existing["api_key"] = cleaned
    lines = []
    for k, v in existing.items():
        if isinstance(v, bool):
            lines.append(f"{k} = {'true' if v else 'false'}")
        else:
            esc = str(v).replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'{k} = "{esc}"')
    return _write_private_file(p, "\n".join(lines) + "\n")


def resolve_openapi_key(explicit_key: str | None = None) -> tuple[str | None, str]:
    if explicit_key and explicit_key.strip():
        return explicit_key.strip(), "cli"
    env_k = os.environ.get(ENV_API_KEY, "").strip()
    if env_k:
        return env_k, "env"
    p = openapi_config_path()
    if p.is_file():
        try:
            import tomllib
            cfg = tomllib.loads(p.read_text(encoding="utf-8"))
            val = cfg.get("api_key")
            if isinstance(val, str) and val.strip():
                return val.strip(), "config"
        except Exception:
            pass
    return None, "none"


def build_pkce_pair() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def discover_oauth_endpoints(timeout: float = 15.0) -> dict[str, str]:
    defaults = {
        "authorization_endpoint": OAUTH_AUTHORIZE_URL,
        "token_endpoint": OAUTH_TOKEN_URL,
        "registration_endpoint": OAUTH_REGISTER_URL,
        "revocation_endpoint": OAUTH_REVOKE_URL,
        "resource": CANVAS_MCP_URL,
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(OAUTH_DISCOVERY_URL)
            if resp.status_code == 200:
                doc = resp.json()
                if isinstance(doc, dict):
                    for k in ("authorization_endpoint", "token_endpoint", "registration_endpoint", "revocation_endpoint"):
                        if isinstance(doc.get(k), str) and doc[k].startswith("http"):
                            defaults[k] = doc[k]
    except Exception:
        pass
    return defaults


def register_oauth_public_client(redirect_uri: str, endpoints: dict[str, str] | None = None) -> dict[str, Any]:
    eps = endpoints or discover_oauth_endpoints()
    payload = {
        "client_name": "maoziqi-aivideo-workflow-agent",
        "redirect_uris": [redirect_uri],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.post(eps["registration_endpoint"], json=payload)
        if resp.status_code >= 400:
            raise RhPlatformError("OAUTH_REGISTER_FAILED", f"动态注册 OAuth 客户端失败 ({resp.status_code}): {mask_secret(resp.text[:400])}")
        data = resp.json()
        if not isinstance(data, dict) or not data.get("client_id"):
            raise RhPlatformError("OAUTH_REGISTER_FAILED", "动态注册未返回有效的 client_id。")
        return data


def perform_oauth_pkce_login(
    *,
    open_browser: bool = True,
    manual: bool = False,
    manual_code_or_url: str | None = None,
    callback_timeout_sec: int = 300,
    port: int = 0,
) -> dict[str, Any]:
    """Complete RFC 7591 + OAuth 2.1 PKCE login for RunningHub `rhTV` Canvas MCP."""
    eps = discover_oauth_endpoints()
    verifier, challenge = build_pkce_pair()
    state = secrets.token_urlsafe(24)

    if manual:
        redirect_uri = "http://127.0.0.1:18923/oauth/callback"
        reg = register_oauth_public_client(redirect_uri, eps)
        client_id = str(reg["client_id"])
        auth_params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": DEFAULT_SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": CANVAS_MCP_URL,
        }
        auth_url = f"{eps['authorization_endpoint']}?{urllib.parse.urlencode(auth_params)}"
        if not manual_code_or_url:
            print(f"请在浏览器打开以下链接完成 RunningHub 授权：\n{auth_url}\n", flush=True)
            raw_in = input("授权跳转后，请粘贴浏览器地址栏完整回调 URL（或 code 参数值）：").strip()
        else:
            raw_in = manual_code_or_url.strip()
        code = _extract_code_from_input(raw_in, expected_state=None)
        return _exchange_authorization_code(
            token_endpoint=eps["token_endpoint"],
            client_id=client_id,
            code=code,
            redirect_uri=redirect_uri,
            code_verifier=verifier,
        )

    # Automatic local loopback server callback
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", port))
    actual_port = sock.getsockname()[1]
    sock.close()

    redirect_uri = f"http://127.0.0.1:{actual_port}/oauth/callback"
    reg = register_oauth_public_client(redirect_uri, eps)
    client_id = str(reg["client_id"])

    received: dict[str, str] = {}
    done_evt = threading.Event()

    class _CallbackHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if "error" in qs:
                received["error"] = qs["error"][0]
                received["error_description"] = qs.get("error_description", [""])[0]
            if "code" in qs:
                received["code"] = qs["code"][0]
            if "state" in qs:
                received["state"] = qs["state"][0]
            body = (
                "<html><meta charset='utf-8'><body style='font-family:sans-serif;padding:2rem'>"
                "<h2>RunningHub (rhTV) 授权已完成</h2><p>请关闭此页面返回终端或 Agent 会话。</p></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            done_evt.set()

    httpd = http.server.HTTPServer(("127.0.0.1", actual_port), _CallbackHandler)
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()
    try:
        auth_params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": DEFAULT_SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": CANVAS_MCP_URL,
        }
        auth_url = f"{eps['authorization_endpoint']}?{urllib.parse.urlencode(auth_params)}"
        print(f"[RunningHub OAuth] 正在等待浏览器授权（超时 {callback_timeout_sec}s）：\n{auth_url}", flush=True)
        if open_browser:
            try:
                webbrowser.open(auth_url)
            except Exception:
                pass
        if not done_evt.wait(timeout=callback_timeout_sec):
            raise RhPlatformError("OAUTH_TIMEOUT", f"等待浏览器 OAuth 回调超时（{callback_timeout_sec}s）。无桌面环境请改用 `--manual`。")
    finally:
        httpd.shutdown()
        httpd.server_close()

    if "error" in received:
        raise RhPlatformError("OAUTH_DENIED", f"用户拒绝或授权失败: {received['error']} {received.get('error_description', '')}")
    if received.get("state") != state:
        raise RhPlatformError("OAUTH_STATE_MISMATCH", "OAuth 回调 state 校验不匹配。")
    code = received.get("code", "")
    if not code:
        raise RhPlatformError("OAUTH_NO_CODE", "OAuth 回调未包含授权 code。")
    return _exchange_authorization_code(
        token_endpoint=eps["token_endpoint"],
        client_id=client_id,
        code=code,
        redirect_uri=redirect_uri,
        code_verifier=verifier,
    )


def _extract_code_from_input(raw_in: str, expected_state: str | None = None) -> str:
    if raw_in.startswith("http://") or raw_in.startswith("https://"):
        parsed = urllib.parse.urlparse(raw_in)
        qs = urllib.parse.parse_qs(parsed.query)
        if expected_state and qs.get("state", [None])[0] != expected_state:
            raise RhPlatformError("OAUTH_STATE_MISMATCH", "回调 URL 中的 state 不匹配。")
        code = qs.get("code", [""])[0]
        if not code:
            raise RhPlatformError("OAUTH_NO_CODE", "粘贴的回调 URL 中未找到 code 参数。")
        return code
    return raw_in


def _exchange_authorization_code(
    *,
    token_endpoint: str,
    client_id: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
) -> dict[str, Any]:
    form = {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "code": code,
        "redirect_uri": redirect_uri,
        "code_verifier": code_verifier,
        "resource": CANVAS_MCP_URL,
    }
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.post(token_endpoint, data=form)
        if resp.status_code >= 400:
            raise RhPlatformError("OAUTH_TOKEN_FAILED", f"换取 OAuth Token 失败 ({resp.status_code}): {mask_secret(resp.text[:400])}")
        tok = resp.json()
        if not isinstance(tok, dict) or not tok.get("access_token"):
            raise RhPlatformError("OAUTH_TOKEN_FAILED", "Token 端点未返回 access_token。")
        tok["client_id"] = client_id
        tok["token_endpoint"] = token_endpoint
        save_oauth_record(tok)
        return tok


def refresh_oauth_token(record: dict[str, Any]) -> dict[str, Any]:
    refresh_tok = str(record.get("refresh_token") or "").strip()
    client_id = str(record.get("client_id") or "").strip()
    token_ep = str(record.get("token_endpoint") or OAUTH_TOKEN_URL).strip()
    if not refresh_tok or not client_id:
        raise RhPlatformError("NO_REFRESH_TOKEN", "本地 OAuth 凭据已过期且无可用 refresh_token，请重新运行 `auth login`。")
    form = {
        "grant_type": "refresh_token",
        "client_id": client_id,
        "refresh_token": refresh_tok,
        "resource": CANVAS_MCP_URL,
    }
    with httpx.Client(timeout=20.0, follow_redirects=True) as client:
        resp = client.post(token_ep, data=form)
        if resp.status_code >= 400:
            raise RhPlatformError("OAUTH_REFRESH_FAILED", f"刷新 OAuth Token 失败 ({resp.status_code}): {mask_secret(resp.text[:400])}")
        tok = resp.json()
        if not isinstance(tok, dict) or not tok.get("access_token"):
            raise RhPlatformError("OAUTH_REFRESH_FAILED", "刷新响应未包含 access_token。")
        merged = {**record, **tok}
        merged["saved_at"] = int(time.time())
        if "expires_in" in tok:
            merged["expires_at"] = int(time.time()) + int(tok["expires_in"])
        save_oauth_record(merged)
        return merged


def resolve_canvas_bearer_token(explicit_token: str | None = None) -> tuple[str | None, str]:
    """Resolve Bearer token for `rhTV` Canvas MCP (`cli` -> `env` -> `oauth_file` with auto-refresh)."""
    if explicit_token and explicit_token.strip():
        return explicit_token.strip(), "cli"
    env_tok = os.environ.get(ENV_CANVAS_TOKEN, "").strip()
    if env_tok:
        return env_tok, "env"
    rec = load_oauth_record()
    acc = str(rec.get("access_token") or "").strip()
    if not acc:
        return None, "none"
    exp = rec.get("expires_at")
    if isinstance(exp, (int, float)) and time.time() >= float(exp) - 60:
        if rec.get("refresh_token") and rec.get("client_id"):
            rec = refresh_oauth_token(rec)
            acc = str(rec.get("access_token") or "").strip()
    return (acc or None), "oauth_file"


def check_openapi_account(explicit_key: str | None = None) -> dict[str, Any]:
    key, source = resolve_openapi_key(explicit_key)
    if not key:
        return {"configured": False, "source": "none", "status": "no_key"}
    prefix = key[:4] + "****" if len(key) >= 4 else "****"
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.post(
                ACCOUNT_STATUS_URL,
                json={"apikey": key},
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            )
            resp.raise_for_status()
            body = resp.json()
    except Exception as exc:
        return {"configured": True, "source": source, "key_prefix": prefix, "status": "error", "message": mask_secret(str(exc))}

    if body.get("code") != 0:
        return {
            "configured": True,
            "source": source,
            "key_prefix": prefix,
            "status": "invalid_key",
            "message": str(body.get("msg") or "API Key 校验未通过"),
        }
    data = body.get("data") or {}
    return {
        "configured": True,
        "source": source,
        "key_prefix": prefix,
        "status": "ready",
        "remain_money": data.get("remainMoney", "0"),
        "remain_points": data.get("remainPoint", 0),
        "remain_coins": data.get("remainCoins", "0"),
        "currency": data.get("currency", "CNY"),
        "running_tasks": data.get("currentTaskCounts", "0"),
        "api_type": data.get("apiType", ""),
    }


def _parse_mcp_http_body(content_type: str, text: str) -> dict[str, Any]:
    ct = (content_type or "").lower()
    if "text/event-stream" in ct or text.lstrip().startswith(("event:", "data:")):
        last_json: dict[str, Any] | None = None
        data_buf: list[str] = []
        for line in text.splitlines() + [""]:
            if line.startswith("data:"):
                data_buf.append(line[5:].strip())
            elif not line.strip() and data_buf:
                joined = "\n".join(data_buf).strip()
                data_buf = []
                if joined and joined != "[DONE]":
                    try:
                        obj = json.loads(joined)
                        if isinstance(obj, dict):
                            last_json = obj
                    except ValueError:
                        pass
        if last_json is not None:
            return last_json
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    raise RhPlatformError("MCP_PARSE_ERROR", f"无法解析 RunningHub MCP 响应: {mask_secret(text[:400])}")


class RhCanvasMcpClient:
    """Streamable HTTP JSON-RPC 2.0 client for `https://www.runninghub.cn/canvas-api/v1/mcp`."""

    def __init__(self, bearer_token: str | None = None, mcp_url: str = CANVAS_MCP_URL, timeout: float = 90.0):
        tok, src = resolve_canvas_bearer_token(bearer_token)
        if not tok:
            raise RhPlatformError(
                "AUTH_REQUIRED",
                "尚未配置 RunningHub (rhTV) 画布 OAuth 鉴权。请先运行 `python3 tools/runninghub/rh_tool.py auth login` 完成浏览器授权，"
                "或设置环境变量 `RUNNINGHUB_CANVAS_TOKEN`。",
            )
        self.token = tok
        self.token_source = src
        self.mcp_url = mcp_url
        self.timeout = timeout
        self.session_id: str | None = None
        self._req_seq = 0
        self._initialized = False
        self._http = httpx.Client(timeout=timeout, follow_redirects=True)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "RhCanvasMcpClient":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _headers(self) -> dict[str, str]:
        h = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    def _rpc(self, method: str, params: dict[str, Any] | None = None, *, is_notification: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        if not is_notification:
            self._req_seq += 1
            payload["id"] = self._req_seq

        resp = self._http.post(self.mcp_url, json=payload, headers=self._headers(), timeout=self.timeout)
        if resp.status_code == 401 and self.token_source == "oauth_file":
            rec = load_oauth_record()
            if rec.get("refresh_token") and rec.get("client_id"):
                refreshed = refresh_oauth_token(rec)
                self.token = str(refreshed["access_token"])
                resp = self._http.post(self.mcp_url, json=payload, headers=self._headers(), timeout=self.timeout)

        if resp.status_code == 401:
            raise RhPlatformError("UNAUTHORIZED", "RunningHub OAuth Token 已失效或未授权，请重新运行 `auth login`。")
        if resp.status_code >= 400:
            raise RhPlatformError("MCP_HTTP_ERROR", f"MCP HTTP {resp.status_code}: {mask_secret(resp.text[:500])}")

        sid = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id")
        if sid:
            self.session_id = sid

        if is_notification or resp.status_code == 202 or not resp.text.strip():
            return {}

        msg = _parse_mcp_http_body(resp.headers.get("content-type", ""), resp.text)
        if "error" in msg and msg["error"]:
            err = msg["error"]
            code = err.get("code", "MCP_RPC_ERROR") if isinstance(err, dict) else "MCP_RPC_ERROR"
            emsg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise RhPlatformError(f"MCP_{code}", emsg, details=err)
        return msg.get("result") if isinstance(msg.get("result"), dict) else {"value": msg.get("result")}

    def ensure_initialized(self) -> dict[str, Any]:
        if self._initialized:
            return {}
        res = self._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "maoziqi-rh-platform-tool", "version": "1.0.0"},
            },
        )
        try:
            self._rpc("notifications/initialized", is_notification=True)
        except Exception:
            pass
        self._initialized = True
        return res

    def list_tools(self) -> list[dict[str, Any]]:
        self.ensure_initialized()
        res = self._rpc("tools/list", {})
        tools = res.get("tools")
        return tools if isinstance(tools, list) else []

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        self.ensure_initialized()
        clean_name = name.removeprefix("mcp__rhTV__")
        res = self._rpc("tools/call", {"name": clean_name, "arguments": arguments or {}})
        is_err = bool(res.get("isError"))
        structured = res.get("structuredContent")
        texts: list[str] = []
        for item in res.get("content") or []:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                texts.append(item["text"])
        parsed_body: Any = structured
        if parsed_body is None and texts:
            joined = "\n".join(texts).strip()
            try:
                parsed_body = json.loads(joined)
            except ValueError:
                parsed_body = {"raw_text": joined}
        if parsed_body is None:
            parsed_body = res

        if is_err:
            raise RhPlatformError("CANVAS_TOOL_ERROR", f"工具 `{clean_name}` 返回错误: {json.dumps(parsed_body, ensure_ascii=False)[:800]}", details=parsed_body)
        if isinstance(parsed_body, dict) and parsed_body.get("ok") is False:
            err_obj = parsed_body.get("error") or {}
            ecode = err_obj.get("code", "CANVAS_REJECTED") if isinstance(err_obj, dict) else "CANVAS_REJECTED"
            emsg = (
                parsed_body.get("errorMessage")
                or (err_obj.get("message") if isinstance(err_obj, dict) else None)
                or json.dumps(parsed_body, ensure_ascii=False)[:600]
            )
            raise RhPlatformError(str(ecode), str(emsg), details=parsed_body)
        return parsed_body if isinstance(parsed_body, dict) else {"data": parsed_body}


def download_url_to_file(url: str, dest: Path, timeout: float = 300.0) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with dest.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)
    return dest
