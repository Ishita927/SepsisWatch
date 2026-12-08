// import { LayoutDashboard, Users, UserPlus, History, Settings, LogOut, HeartPulse } from "lucide-react";
// import { useAuth } from "../context/AuthContext";
// import { NavLink, Outlet, Link } from "react-router-dom";
// import { useApi } from "../hooks/useApi";
// import { getAlertCount } from "../services/dashboardService";

// const NAV = [
//   { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
//   { to: "/patients", label: "Patients", icon: Users, end: true },
//   { to: "/patients/new", label: "Add Patient", icon: UserPlus },
//   { to: "/replay", label: "Historical Replay", icon: History },
//   { to: "/settings", label: "Settings", icon: Settings },
// ];
// const alertCount = useApi(() => getAlertCount(), [], { pollMs: 15000 });

// export default function MainLayout() {
//   const { user, logout } = useAuth();
//   return (
//     <div className="flex h-full">
//       <aside className="flex w-60 shrink-0 flex-col border-r border-slate-800 bg-slate-900">
//         <div className="flex items-center gap-2 px-5 py-5">
//           <HeartPulse className="h-6 w-6 text-red-400" />
//           <span className="text-lg font-bold text-white">SepsisWatch</span>
//         </div>
//         <nav className="flex-1 space-y-1 px-3">
//           {NAV.map(({ to, label, icon: Icon, end }) => (
//             <NavLink key={to} to={to} end={end}
//               className={({ isActive }) =>
//                 `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
//                   isActive ? "bg-blue-600/20 text-blue-300" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"}`}>
//               <Icon className="h-4 w-4" /> {label}
//             </NavLink>
//           ))}
//         </nav>
//         <div className="border-t border-slate-800 p-4">
//           <p className="truncate text-sm font-medium text-slate-200">{user?.full_name || user?.email}</p>
//           <p className="text-xs capitalize text-slate-500">{user?.role}</p>
//           <button onClick={logout}
//             className="mt-3 flex items-center gap-2 text-sm text-slate-400 hover:text-red-400">
//             <LogOut className="h-4 w-4" /> Logout
//           </button>
//         </div>
//       </aside>

//       <div className="flex min-w-0 flex-1 flex-col">
//         {/* <div className="border-b border-amber-500/20 bg-amber-500/5 px-6 py-2 text-xs text-amber-300">
//           Research prototype. Model output supports clinical review and is not a diagnosis.
//         </div> */}
//         <div className="flex items-center justify-between border-b border-amber-500/20 bg-amber-500/5 px-6 py-2 text-xs text-amber-300">
//           <span>Research prototype. Model output supports clinical review and is not a diagnosis.</span>
//           <Link to="/" className="rounded-full bg-red-500/20 px-3 py-1 font-semibold text-red-300">
//               {alertCount.data?.open ?? 0} open alerts
//           </Link>
//         </div>
//         <main className="flex-1 overflow-y-auto p-6">
//           <Outlet />
//         </main>
//       </div>
//     </div>
//   );
// }


import { LayoutDashboard, Users, UserPlus, History, Settings, LogOut, HeartPulse } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { NavLink, Outlet, Link } from "react-router-dom";
import { useApi } from "../hooks/useApi";
import { getAlertCount } from "../services/dashboardService";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/patients", label: "Patients", icon: Users, end: true },
  { to: "/patients/new", label: "Add Patient", icon: UserPlus },
  { to: "/replay", label: "Historical Replay", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function MainLayout() {
  const { user, logout } = useAuth();

  // Hooks must be called inside the component body, never at module level
  const alertCount = useApi(() => getAlertCount(), [], { pollMs: 15000 });

  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col border-r border-slate-800 bg-slate-900">
        <div className="flex items-center gap-2 px-5 py-5">
          <HeartPulse className="h-6 w-6 text-red-400" />
          <span className="text-lg font-bold text-white">SepsisWatch</span>
        </div>
        <nav className="flex-1 space-y-1 px-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive ? "bg-blue-600/20 text-blue-300" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"}`}>
              <Icon className="h-4 w-4" /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-800 p-4">
          <p className="truncate text-sm font-medium text-slate-200">{user?.full_name || user?.email}</p>
          <p className="text-xs capitalize text-slate-500">{user?.role}</p>
          <button onClick={logout}
            className="mt-3 flex items-center gap-2 text-sm text-slate-400 hover:text-red-400">
            <LogOut className="h-4 w-4" /> Logout
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center justify-between border-b border-amber-500/20 bg-amber-500/5 px-6 py-2 text-xs text-amber-300">
          <span>Research prototype. Model output supports clinical review and is not a diagnosis.</span>
          <Link to="/" className="rounded-full bg-red-500/20 px-3 py-1 font-semibold text-red-300">
            {alertCount.data?.open ?? 0} open alerts
          </Link>
        </div>
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}