import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, type CopilotMsg, type CopilotReply } from "../lib/api";
import { PanelMessage } from "../components/Panel";

const SUGGESTIONS = [
  "How is my paper portfolio doing?",
  "What does the model think of NVDA?",
  "Compare AAPL and MSFT on valuation",
  "What's the news on Tesla?",
];

// Tool name -> what it actually read, so the trace reads as provenance rather
// than as internal plumbing.
const TOOL_LABEL: Record<string, string> = {
  search_symbols: "symbol search",
  get_quote: "live quotes",
  get_company_overview: "company overview",
  get_financial_statements: "financial statements",
  get_price_history: "price history",
  get_model_view: "factor model",
  get_model_ranking: "model ranking",
  get_news: "news + sentiment",
  get_portfolio: "paper portfolio",
};

interface Turn extends CopilotMsg { reply?: CopilotReply }

export function CopilotPanel() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  const { data: status } = useQuery({
    queryKey: ["copilotStatus"], queryFn: api.copilotStatus,
    staleTime: 60000, retry: false,
  });

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); },
    [turns, busy]);

  const send = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setDraft("");
    // Send only role/content — the reply metadata is local display state.
    const history: CopilotMsg[] = [
      ...turns.map(({ role, content }) => ({ role, content })),
      { role: "user" as const, content: q },
    ];
    setTurns((t) => [...t, { role: "user", content: q }]);
    setBusy(true);
    try {
      const reply = await api.copilotChat(history);
      setTurns((t) => [...t, {
        role: "assistant",
        content: reply.answer ?? reply.error ?? "No answer returned.",
        reply,
      }]);
    } catch (e) {
      setTurns((t) => [...t, {
        role: "assistant",
        content: `Request failed: ${e instanceof Error ? e.message : String(e)}`,
      }]);
    } finally {
      setBusy(false);
    }
  };

  if (status && !status.available) {
    return (
      <PanelMessage>
        <div className="space-y-2 text-left">
          <div className="font-semibold text-term-text">Copilot needs an API key</div>
          <div>
            Add <code className="text-term-accent">ANTHROPIC_API_KEY=…</code> to the
            project's <code>.env</code> and restart the backend.
          </div>
          <div className="text-[10px]">
            Get one at console.anthropic.com. The key is read only by the Python
            backend — it is never sent to this window. Unlike the rest of the
            terminal, this panel is not free to run: it bills per request.
          </div>
        </div>
      </PanelMessage>
    );
  }

  return (
    <div className="flex h-full flex-col text-xs">
      <div className="min-h-0 flex-1 overflow-auto p-2">
        {turns.length === 0 && (
          <div className="space-y-2">
            <div className="text-term-dim">
              Ask about markets, your paper portfolio, or what this terminal's
              model thinks. Every answer is built from live tool calls against
              your own panels' data — the sources used are listed under each reply.
            </div>
            <div className="flex flex-wrap gap-1">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => send(s)}
                  className="no-drag rounded border border-term-border/60 px-2 py-1 text-[10px] text-term-dim hover:border-term-accent hover:text-term-accent">
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((t, i) => (
          <div key={i} className="mb-3">
            {t.role === "user" ? (
              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-lg bg-term-accent/15 px-2.5 py-1.5 text-term-text">
                  {t.content}
                </div>
              </div>
            ) : (
              <div className="max-w-[92%]">
                <div className="whitespace-pre-wrap leading-relaxed text-term-text">
                  {t.content}
                </div>
                {t.reply?.trace && t.reply.trace.length > 0 && (
                  <div className="mt-1 flex flex-wrap items-center gap-1">
                    <span className="text-[9px] uppercase tracking-wide text-term-dim">
                      built from
                    </span>
                    {[...new Set(t.reply.trace.map((x) => x.tool))].map((tool) => (
                      <span key={tool}
                        className="rounded bg-term-head px-1.5 py-0.5 text-[9px] text-term-dim">
                        {TOOL_LABEL[tool] ?? tool}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}

        {busy && <div className="text-term-dim">Thinking and pulling live data…</div>}
        <div ref={endRef} />
      </div>

      <div className="no-drag border-t border-term-border p-2">
        <div className="flex gap-1">
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(draft); }
            }}
            placeholder="Ask about a symbol, your portfolio, or the model…"
            disabled={busy}
            className="flex-1 rounded bg-term-head px-2 py-1.5 text-xs text-term-text outline-none placeholder:text-term-dim focus:ring-1 focus:ring-term-accent disabled:opacity-50"
          />
          <button onClick={() => send(draft)} disabled={busy || !draft.trim()}
            className="rounded bg-term-accent px-3 py-1.5 text-[11px] font-bold text-black disabled:opacity-40">
            Ask
          </button>
          {turns.length > 0 && (
            <button onClick={() => setTurns([])} disabled={busy}
              className="rounded border border-term-border px-2 py-1.5 text-[10px] text-term-dim hover:text-term-text"
              title="Clear the conversation">
              ⟳
            </button>
          )}
        </div>
        <div className="mt-1 text-[9px] leading-snug text-term-dim">
          ⚠ Research tool, not investment advice. Answers are grounded in live tool
          calls, but free-tier data is delayed/partial and the model's edge is small —
          verify anything you'd act on. Billed per request by Anthropic.
        </div>
      </div>
    </div>
  );
}
