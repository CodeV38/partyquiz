import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import confetti from "canvas-confetti";
import { ArrowLeft, Crown, RefreshCw } from "lucide-react";
import { api, ApiError } from "../api";
import { useGameSocket } from "../hooks/useGameSocket";
import { GlassCard } from "../components/ui/GlassCard";
import { Leaderboard } from "../components/ui/Leaderboard";
import { Podium } from "../components/ui/Podium";
import { formatScore } from "../lib/utils";
import type { LeaderboardEntry, RoomInfo } from "../types";

export function ResultsPage() {
  const { roomCode: rawCode } = useParams();
  const roomCode = (rawCode || "").toUpperCase();
  const [room, setRoom] = useState<RoomInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { state } = useGameSocket({ roomCode: roomCode || undefined, role: "screen", enabled: Boolean(roomCode) });

  useEffect(() => {
    if (!roomCode) return;
    api
      .getRoom(roomCode)
      .then(setRoom)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Комната не найдена"));
  }, [roomCode]);

  useEffect(() => {
    if (state?.phase === "FINISHED") {
      confetti({ particleCount: 140, spread: 75, origin: { y: 0.65 } });
    }
  }, [state?.phase]);

  const leaderboard: LeaderboardEntry[] = useMemo(() => {
    if (state?.leaderboard?.length) return state.leaderboard;
    if (!room) return [];
    if (room.mode === "team") {
      return [...room.teams]
        .sort((a, b) => b.score - a.score || a.name.localeCompare(b.name))
        .map((team, index) => ({ rank: index + 1, id: team.id, name: team.name, score: team.score, color: team.color }));
    }
    return [...room.players]
      .sort((a, b) => b.score - a.score || a.name.localeCompare(b.name))
      .map((player, index) => ({ rank: index + 1, id: player.id, name: player.name, score: player.score }));
  }, [state, room]);

  const winner = leaderboard[0];

  return (
    <main className="mx-auto flex min-h-[100dvh] w-full max-w-5xl flex-col px-4 py-6 md:px-8">
      <header className="flex items-center justify-between">
        <Link
          to="/"
          className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm font-semibold text-slate-200 transition hover:bg-white/10"
        >
          <ArrowLeft className="h-4 w-4" /> На главную
        </Link>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-sm font-semibold text-slate-200 transition hover:bg-white/10"
        >
          <RefreshCw className="h-4 w-4" /> Обновить
        </button>
      </header>

      {error ? (
        <GlassCard className="mx-auto mt-16 w-full max-w-md p-6 text-center">
          <h1 className="font-display text-2xl font-bold text-white">Не получилось загрузить результаты</h1>
          <p className="mt-2 text-sm text-slate-300">{error}</p>
        </GlassCard>
      ) : !room ? (
        <div className="flex flex-1 items-center justify-center text-slate-300">Загружаем результаты...</div>
      ) : (
        <>
          <div className="mt-8 text-center">
            <div className="inline-flex items-center gap-2 rounded-full border border-yellow-300/30 bg-yellow-300/10 px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-yellow-100">
              <Crown className="h-4 w-4" /> {state?.phase === "FINISHED" ? "Игра завершена" : "Текущие результаты"}
            </div>
            <h1 className="mt-4 font-display text-4xl font-extrabold text-white md:text-5xl">
              {winner ? `Победитель — ${winner.name}` : room.title}
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              Комната <span className="font-display font-bold tracking-widest text-slate-200">{room.code}</span> · {room.title}
            </p>
            {winner && (
              <div className="mt-2 inline-flex rounded-full border border-yellow-300/25 bg-yellow-300/10 px-4 py-1.5 font-display text-lg font-bold text-yellow-100">
                {formatScore(winner.score)} баллов
              </div>
            )}
          </div>

          {leaderboard.length > 0 && (
            <div className="mt-8">
              <Podium entries={leaderboard} className="mx-auto" />
            </div>
          )}

          <GlassCard className="mt-8 p-5">
            <div className="mb-3 font-display text-lg font-bold text-white">Таблица лидеров</div>
            <Leaderboard entries={leaderboard} />
          </GlassCard>
        </>
      )}
    </main>
  );
}
