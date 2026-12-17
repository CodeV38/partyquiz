import { useEffect, useRef, useState } from "react";
import { Pause, Play, RotateCcw, Volume2 } from "lucide-react";
import { cn, mediaUrl } from "../../lib/utils";

interface MediaPlayerProps {
  mediaType: string;
  mediaUrl: string | null;
  autoPlay?: boolean;
  className?: string;
  compact?: boolean;
}

export function MediaPlayer({ mediaType, mediaUrl: rawUrl, autoPlay = false, className, compact = false }: MediaPlayerProps) {
  const url = mediaUrl(rawUrl);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [blocked, setBlocked] = useState(false);

  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    setPlaying(false);
    setBlocked(false);
    audio.load();
    if (autoPlay) {
      audio
        .play()
        .then(() => setPlaying(true))
        .catch(() => setBlocked(true));
    }
    return () => {
      audio.pause();
    };
  }, [url, autoPlay, mediaType]);

  if (!url || mediaType === "none") return null;

  if (mediaType === "image") {
    return (
      <div className={cn("flex items-center justify-center overflow-hidden rounded-2xl border border-white/10 bg-black/25", className)}>
        <img src={url} alt="Медиа вопроса" className={cn("max-h-full max-w-full object-contain", compact ? "max-h-64" : "max-h-[34vh]")} />
      </div>
    );
  }

  const toggle = () => {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) {
      audio
        .play()
        .then(() => {
          setPlaying(true);
          setBlocked(false);
        })
        .catch(() => setBlocked(true));
    } else {
      audio.pause();
      setPlaying(false);
    }
  };

  const restart = () => {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = 0;
    audio
      .play()
      .then(() => {
        setPlaying(true);
        setBlocked(false);
      })
      .catch(() => setBlocked(true));
  };

  return (
    <div className={cn("flex flex-col gap-3 rounded-2xl border border-white/10 bg-black/25 p-4", className)}>
      <audio ref={audioRef} src={url} preload="auto" onEnded={() => setPlaying(false)} />
      <div className="flex items-center gap-4">
        <div className="flex h-10 items-end gap-1" aria-hidden="true">
          {[0, 1, 2, 3, 4].map((i) => (
            <span
              key={i}
              className={cn("w-1.5 rounded-full bg-gradient-to-t from-fuchsia-500 to-cyan-300", playing ? "eq-bar" : "opacity-35")}
              style={{ height: `${16 + (i % 3) * 7}px`, animationDelay: `${i * 0.12}s` }}
            />
          ))}
        </div>
        <div className="min-w-0 flex-1">
          <div className="font-display text-sm font-semibold text-white">Музыкальный вопрос</div>
          <div className="text-xs text-slate-400">
            {blocked ? "Браузер заблокировал автозапуск — нажмите кнопку" : playing ? "Играет фрагмент" : "Фрагмент остановлен"}
          </div>
        </div>
        <button
          type="button"
          onClick={toggle}
          className={cn(
            "flex items-center gap-2 rounded-xl border border-white/15 bg-white/10 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/20",
            blocked && "bg-rose-500/25 ring-2 ring-rose-400/50",
          )}
        >
          {blocked && <Volume2 className="h-4 w-4" />}
          {!blocked && (playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />)}
          {blocked ? "Включить звук" : playing ? "Пауза" : "Играть"}
        </button>
        <button
          type="button"
          onClick={restart}
          className="rounded-xl border border-white/15 bg-white/10 p-2 text-white transition hover:bg-white/20"
          aria-label="Повторить фрагмент"
        >
          <RotateCcw className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
