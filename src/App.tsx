import { useEffect, useMemo, useState } from 'react';
import { Check, Copy, Play, RotateCcw, Search, ShieldAlert } from 'lucide-react';
import { ENV_FIELDS, PROJECT_FILES } from './data/projectMap';

const GROUPS = ['All', 'Config', 'Core', 'Services', 'Engine', 'Handlers', 'Tests & Docs'] as const;

const STREAM_LINES = [
  'AI Group Controller',
  'Multi-account Hinglish persona manager with APInex AI & Group Revival Tagger.',
  'Accounts Online: 2 / 2  |  Active AI Groups: 4  |  Pending Schedules: 1',
  "Har managed account ke bio me 'AI controlled account' rakhein. Secrets sirf .env me safe hain.",
];

export default function App() {
  const [groupFilter, setGroupFilter] = useState<(typeof GROUPS)[number]>('All');
  const [query, setQuery] = useState('');
  const [envValues, setEnvValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(ENV_FIELDS.map((f) => [f.key, f.defaultVal]))
  );
  const [copied, setCopied] = useState(false);
  const [previewStep, setPreviewStep] = useState<number>(STREAM_LINES.length);
  const [streaming, setStreaming] = useState(false);

  const filteredFiles = useMemo(() => {
    const q = query.trim().toLowerCase();
    return PROJECT_FILES.filter((entry) => {
      const matchGroup = groupFilter === 'All' || entry.group === groupFilter;
      const matchQuery =
        !q ||
        entry.path.toLowerCase().includes(q) ||
        entry.summary.toLowerCase().includes(q);
      return matchGroup && matchQuery;
    });
  }, [groupFilter, query]);

  const generatedEnv = useMemo(() => {
    const lines = [
      'BOT_TOKEN=YOUR_TELEGRAM_BOT_TOKEN_HERE',
      'API_ID=12345678',
      'API_HASH=your_telegram_api_hash_here',
      `ADMIN_IDS=${envValues.ADMIN_IDS || '123456789'}`,
      'SESSION_ENCRYPTION_KEY=',
      `APINEX_BASE_URL=${envValues.APINEX_BASE_URL || 'https://api.apinex.bond/v1'}`,
      'APINEX_API_KEY=sk-apx-your-key-here',
      `APINEX_MODEL=${envValues.APINEX_MODEL || 'free/deepseek-v4.1-flash'}`,
      `APINEX_TAG_MODEL=${envValues.APINEX_TAG_MODEL || ''}`,
      `DEFAULT_DM_COOLDOWN_HOURS=${envValues.DEFAULT_DM_COOLDOWN_HOURS || '12'}`,
      `DEFAULT_DEBOUNCE_SECONDS=${envValues.DEFAULT_DEBOUNCE_SECONDS || '4.5'}`,
      'DEFAULT_START_ANIMATION=true',
      'DATABASE_PATH=data/bot.sqlite3',
    ];
    return lines.join('\n');
  }, [envValues]);

  useEffect(() => {
    if (!streaming) return;
    if (previewStep >= STREAM_LINES.length) {
      setStreaming(false);
      return;
    }
    const timer = window.setTimeout(() => setPreviewStep((prev) => prev + 1), 420);
    return () => window.clearTimeout(timer);
  }, [streaming, previewStep]);

  const handleCopyEnv = async () => {
    try {
      await navigator.clipboard.writeText(generatedEnv);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const replayStream = () => {
    setPreviewStep(1);
    setStreaming(true);
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-8 px-6 py-4">
          <a href="#top" className="text-lg font-bold tracking-tight text-slate-900 whitespace-nowrap shrink-0">
            AI Group Controller
          </a>
          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex">
            <a href="#modules" className="hover:text-slate-900 transition-colors whitespace-nowrap shrink-0">Modules</a>
            <a href="#preview" className="hover:text-slate-900 transition-colors whitespace-nowrap shrink-0">Start Preview</a>
            <a href="#env" className="hover:text-slate-900 transition-colors whitespace-nowrap shrink-0">Env Builder</a>
            <a href="#setup" className="hover:text-slate-900 transition-colors whitespace-nowrap shrink-0">Run Guide</a>
          </nav>
          <a
            href="#setup"
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-slate-800 whitespace-nowrap shrink-0"
          >
            Setup Steps
          </a>
        </div>
      </header>

      <main id="top" className="mx-auto max-w-6xl space-y-12 px-6 py-10">
        <section className="space-y-4">
          <h1 className="max-w-2xl text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl [text-wrap:balance]">
            Modular Python Telegram AI Bot with APInex & Rich Admin Panel
          </h1>
          <p className="max-w-2xl text-base leading-relaxed text-slate-600">
            The complete Python project is ready in <span className="font-mono text-sm text-slate-900">telegram_ai_bot/</span>.
            Run it on your PC, VPS, Railway, or Render with your own <span className="font-mono text-sm text-slate-900">.env</span> credentials—use GitHub sync to push the repository directly.
          </p>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
            <span>{PROJECT_FILES.length} Python & config files</span>
            <span aria-hidden="true">·</span>
            <span>APInex OpenAI-compatible gateway</span>
            <span aria-hidden="true">·</span>
            <span>Bot API 10.1+ Rich Messages</span>
            <span aria-hidden="true">·</span>
            <span>Telethon persistent sessions</span>
          </div>
        </section>

        <section className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <p>
            <strong>Security reminder:</strong> Rotate the bot token from your old script via <span className="font-mono">@BotFather</span> before deploying.
            The new project never hardcodes keys, never saves 2FA passwords, encrypts Telegram sessions, and keeps AI replies honest in line with each account bio.
          </p>
        </section>

        <section id="modules" className="space-y-5">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-xl font-semibold text-slate-900">Project Architecture & Files</h2>
              <p className="text-sm text-slate-500">Filter modules by layer or search by filename and capability.</p>
            </div>
            <label className="relative block w-full md:w-72">
              <span className="sr-only">Search project files</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search modules..."
                className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-1 rounded-lg bg-slate-200/70 p-1">
            {GROUPS.map((grp) => (
              <button
                key={grp}
                type="button"
                onClick={() => setGroupFilter(grp)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                  groupFilter === grp
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {grp}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-500">
                  <th className="px-4 py-3">File Path</th>
                  <th className="px-4 py-3">Layer</th>
                  <th className="px-4 py-3">Responsibility</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredFiles.map((file) => (
                  <tr key={file.path} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-mono text-xs text-slate-900 whitespace-nowrap">{file.path}</td>
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">{file.group}</td>
                    <td className="px-4 py-3 text-slate-700">{file.summary}</td>
                  </tr>
                ))}
                {filteredFiles.length === 0 && (
                  <tr>
                    <td colSpan={3} className="px-4 py-8 text-center text-sm text-slate-500">
                      No modules matched your search filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section id="preview" className="grid gap-6 lg:grid-cols-2 lg:items-stretch">
          <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-6">
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-4">
                <div>
                  <h2 className="text-xl font-semibold text-slate-900">/start Streaming Reveal Preview</h2>
                  <p className="text-sm text-slate-500">Simulates the top-to-bottom draft animation shown to admins.</p>
                </div>
                <button
                  type="button"
                  onClick={replayStream}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 whitespace-nowrap shrink-0"
                >
                  {streaming ? <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" /> : <Play className="h-3.5 w-3.5" aria-hidden="true" />}
                  Replay
                </button>
              </div>

              <div className="min-h-[180px] space-y-3 rounded-lg border border-slate-200 bg-slate-900 p-5 text-sm text-slate-100">
                {STREAM_LINES.slice(0, previewStep).map((line, i) => (
                  <p
                    key={line}
                    className={
                      i === 0
                        ? 'text-base font-semibold text-white'
                        : i === 2
                          ? 'font-mono text-xs text-slate-300 tabular-nums'
                          : 'text-slate-200'
                    }
                  >
                    {line}
                    {streaming && i === previewStep - 1 ? ' ▌' : ''}
                  </p>
                ))}
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2 text-xs font-semibold">
              <div className="rounded-lg bg-emerald-600 px-3 py-2 text-center text-white">Add Account</div>
              <div className="rounded-lg bg-blue-600 px-3 py-2 text-center text-white">Accounts</div>
              <div className="rounded-lg bg-emerald-600 px-3 py-2 text-center text-white">Revive & Tag GC</div>
              <div className="rounded-lg bg-rose-600 px-3 py-2 text-center text-white">Pause All AI</div>
            </div>
          </div>

          <div id="env" className="flex flex-col rounded-xl border border-slate-200 bg-white p-6">
            <div className="mb-4 flex items-center justify-between gap-4">
              <div>
                <h2 className="text-xl font-semibold text-slate-900">Non-Secret .env Template Builder</h2>
                <p className="text-sm text-slate-500">Fill tokens locally after copying—never paste real keys here.</p>
              </div>
              <button
                type="button"
                onClick={handleCopyEnv}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-50 whitespace-nowrap shrink-0"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
                {copied ? 'Copied' : 'Copy .env'}
              </button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {ENV_FIELDS.map((field) => (
                <label key={field.key} className="block space-y-1 text-xs">
                  <span className="font-medium text-slate-600">{field.label}</span>
                  <input
                    type="text"
                    value={envValues[field.key] ?? ''}
                    onChange={(e) => setEnvValues((prev) => ({ ...prev, [field.key]: e.target.value }))}
                    className="w-full rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-900 focus:bg-white focus:outline-none"
                  />
                </label>
              ))}
            </div>

            <pre className="mt-4 flex-1 overflow-x-auto rounded-lg border border-slate-200 bg-slate-950 p-3 font-mono text-xs leading-relaxed text-slate-200">
              {generatedEnv}
            </pre>
          </div>
        </section>

        <section id="setup" className="rounded-xl border border-slate-200 bg-white p-6">
          <h2 className="text-xl font-semibold text-slate-900">Quick Launch Commands</h2>
          <p className="mt-1 text-sm text-slate-500">Run these inside the <span className="font-mono text-slate-800">telegram_ai_bot/</span> directory on your PC or host.</p>
          <pre className="mt-4 overflow-x-auto rounded-lg border border-slate-200 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">{`cd telegram_ai_bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
python3 -m unittest discover -s tests -v
python3 main.py`}</pre>
        </section>
      </main>
    </div>
  );
}
