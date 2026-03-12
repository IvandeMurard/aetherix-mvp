export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen grid lg:grid-cols-2">
      <div className="flex items-center justify-center p-8 bg-zinc-50 dark:bg-zinc-900 border-r">
        {children}
      </div>
      
      <div className="hidden lg:flex flex-col justify-center gap-6 p-12 bg-black text-white">
        <div className="max-w-lg space-y-6">
          <h1 className="text-5xl font-bold tracking-tight">Aetherix</h1>
          <p className="text-xl text-zinc-400">
            The semantic anomaly engine for hospitality operators. Anticipate demand surges. Optimize dispatch. Increase yield.
          </p>
          
          <div className="bg-zinc-900 border border-zinc-800 p-6 rounded-xl mt-8">
            <p className="font-mono text-sm text-green-400">
              [INTEL] Anticipating £4,200 incremental MICE revenue today from 16:00-20:00. Recommend immediate dispatch of 3 Servers. Actively logging decisions.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
