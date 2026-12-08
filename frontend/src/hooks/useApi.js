// import { useEffect, useState } from "react";

// export function useApi(fetcher, deps = []) {
//   const [data, setData] = useState(null);
//   const [error, setError] = useState(null);
//   const [loading, setLoading] = useState(true);

//   useEffect(() => {
//     let cancelled = false;
//     setLoading(true);
//     fetcher()
//       .then((res) => { if (!cancelled) { setData(res.data); setError(null); } })
//       .catch((e) => { if (!cancelled) setError(e.response?.data?.detail || e.message); })
//       .finally(() => { if (!cancelled) setLoading(false); });
//     return () => { cancelled = true; };
//     // eslint-disable-next-line react-hooks/exhaustive-deps
//   }, deps);

//   return { data, error, loading };
// }

// import { useEffect, useState } from "react";

// export function useApi(fetcher, deps = [], { pollMs } = {}) {
//   const [data, setData] = useState(null);
//   const [error, setError] = useState(null);
//   const [loading, setLoading] = useState(true);
//   const [updatedAt, setUpdatedAt] = useState(null);

//   useEffect(() => {
//     let cancelled = false;

//     const run = (first) => {
//       if (first) setLoading(true);
//       fetcher()
//         .then((res) => {
//           if (cancelled) return;
//           setData(res.data);
//           setError(null);
//           setUpdatedAt(new Date());
//         })
//         .catch((e) => { if (!cancelled) setError(e.response?.data?.detail || e.message); })
//         .finally(() => { if (!cancelled && first) setLoading(false); });
//     };

//     run(true);
//     const id = pollMs
//       ? setInterval(() => { if (!document.hidden) run(false); }, pollMs)  // pause in background tabs
//       : null;

//     return () => { cancelled = true; if (id) clearInterval(id); };
//     // eslint-disable-next-line react-hooks/exhaustive-deps
//   }, deps);

//   return { data, error, loading, updatedAt };
// }


import { useEffect, useState } from "react";

export function useApi(fetcher, deps = [], { pollMs } = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updatedAt, setUpdatedAt] = useState(null);

  useEffect(() => {
    let cancelled = false;

    const run = (first) => {
      if (first) setLoading(true);
      // Promise.resolve().then(...) also catches errors thrown synchronously by fetcher
      Promise.resolve()
        .then(() => fetcher())
        .then((res) => {
          if (cancelled) return;
          setData(res.data);
          setError(null);
          setUpdatedAt(new Date());
        })
        .catch((e) => {
          if (!cancelled) setError(e.response?.data?.detail || e.message);
        })
        .finally(() => {
          if (!cancelled && first) setLoading(false);
        });
    };

    run(true);
    const id = pollMs
      ? setInterval(() => {
          if (!document.hidden) run(false); // pause polling in background tabs
        }, pollMs)
      : null;

    return () => {
      cancelled = true;
      if (id) clearInterval(id);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error, loading, updatedAt };
}