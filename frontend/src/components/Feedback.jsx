export function Loading({ text = "Loading..." }) {
  return <div className="p-8 text-center text-sm text-slate-400">{text}</div>;
}

export function ErrorBox({ message }) {
  return (
    <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-300">
      {typeof message === "string" ? message : JSON.stringify(message)}
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-700 p-6 text-center">
      <p className="font-medium text-slate-300">{title}</p>
      {children && <p className="mt-1 text-sm text-slate-500">{children}</p>}
    </div>
  );
}