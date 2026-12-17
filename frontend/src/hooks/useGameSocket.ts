import { useCallback, useEffect, useRef, useState } from "react";
import type { GameState, Role } from "../types";

type SocketStatus = "idle" | "connecting" | "open" | "closed" | "error";

interface Options {
  roomCode: string | undefined;
  role: Role;
  token?: string | null;
  enabled?: boolean;
}

export function useGameSocket({ roomCode, role, token, enabled = true }: Options) {
  const [state, setState] = useState<GameState | null>(null);
  const [status, setStatus] = useState<SocketStatus>("idle");
  const [lastError, setLastError] = useState<string | null>(null);
  const [lastEvent, setLastEvent] = useState<Record<string, unknown> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!enabled || !roomCode) {
      setStatus("idle");
      return;
    }
    let stopped = false;
    let attempts = 0;
    let retryTimer: number | undefined;
    let pingTimer: number | undefined;
    let ws: WebSocket | null = null;
    setStatus("connecting");
    setState(null);

    const connect = () => {
      if (stopped) return;
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const params = new URLSearchParams({ role });
      if (token) params.set("token", token);
      const url = `${proto}://${window.location.host}/ws/${encodeURIComponent(roomCode)}?${params.toString()}`;
      setStatus("connecting");
      ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (stopped || wsRef.current !== ws) return;
        attempts = 0;
        setStatus("open");
        setLastError(null);
        pingTimer = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 20000);
      };

      ws.onmessage = (event) => {
        if (stopped) return;
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "room_state") {
            setState(msg.state as GameState);
          } else if (msg.type === "error") {
            setLastError(String(msg.message || "Ошибка действия"));
          } else if (msg.type !== "pong") {
            setLastEvent(msg as Record<string, unknown>);
          }
        } catch {
          // Игнорируем сообщения с некорректным JSON.
        }
      };

      ws.onclose = (event) => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (stopped || wsRef.current !== ws) return;
        if (event.code === 4401 || event.code === 4404) {
          setStatus("error");
          setLastError(
            event.code === 4404
              ? "Комната не найдена"
              : "Нет доступа. Проверьте токен или войдите в игру заново.",
          );
          return;
        }
        setStatus("closed");
        attempts += 1;
        const delay = Math.min(1000 * 2 ** Math.min(attempts, 4), 5000);
        retryTimer = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        // Закрытие обработает onclose и выполнит переподключение.
      };
    };

    connect();

    return () => {
      stopped = true;
      if (retryTimer) window.clearTimeout(retryTimer);
      if (pingTimer) window.clearInterval(pingTimer);
      if (ws) {
        ws.onclose = null;
        ws.onmessage = null;
        ws.onopen = null;
        try {
          ws.close();
        } catch {
          // ignore
        }
      }
      if (wsRef.current === ws) wsRef.current = null;
    };
  }, [roomCode, role, token, enabled]);

  const send = useCallback((payload: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      setLastError("Соединение ещё не установлено");
      return false;
    }
    ws.send(JSON.stringify(payload));
    return true;
  }, []);

  const clearError = useCallback(() => setLastError(null), []);

  return { state, status, lastError, lastEvent, send, clearError };
}
