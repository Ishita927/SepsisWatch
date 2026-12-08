export default function ComingSoon({ title }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-700 p-10 text-center">
      <h1 className="text-xl font-semibold text-white">{title}</h1>
      <p className="mt-2 text-sm text-slate-500">This page is built in Phase 8B.</p>
    </div>
  );
}