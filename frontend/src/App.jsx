// // import { useEffect, useState } from 'react'
// // import axios from 'axios'
// // import RiskAnalysis from './pages/RiskAnalysis'
// // export default function App() { return <RiskAnalysis /> }

// // export default function App() {
// //   const [status, setStatus] = useState('checking...')

// //   useEffect(() => {
// //     axios.get('/api/v1/health')
// //       .then(r => setStatus(r.data.status))
// //       .catch(() => setStatus('backend unreachable'))
// //   }, [])

// //   return (
// //     <div className="min-h-screen flex items-center justify-center bg-slate-900 text-white">
// //       <div className="text-center">
// //         <h1 className="text-3xl font-bold">SepsisWatch</h1>
// //         <p className="mt-2 text-slate-300">Backend status: {status}</p>
// //       </div>
// //     </div>
// //   )
// // }

// import { Routes, Route, Navigate } from "react-router-dom";
// import ProtectedRoute from "./components/ProtectedRoute";
// import MainLayout from "./layouts/MainLayout";
// import Login from "./pages/Login";
// import Dashboard from "./pages/Dashboard";
// import Patients from "./pages/Patients";
// import PatientDetails from "./pages/PatientDetails";
// import ComingSoon from "./pages/ComingSoon";

// export default function App() {
//   return (
//     <Routes>
//       <Route path="/login" element={<Login />} />
//       <Route element={<ProtectedRoute />}>
//         <Route element={<MainLayout />}>
//           <Route index element={<Dashboard />} />
//           <Route path="patients" element={<Patients />} />
//           <Route path="patients/new" element={<ComingSoon title="Add Patient" />} />
//           <Route path="patients/:patientId" element={<PatientDetails />} />
//           <Route path="patients/:patientId/shap" element={<ComingSoon title="SHAP Explainability" />} />
//           <Route path="patients/:patientId/reports" element={<ComingSoon title="Agentic AI Reports" />} />
//           <Route path="replay" element={<ComingSoon title="Historical Replay" />} />
//           <Route path="replay/:patientId" element={<ComingSoon title="Historical Replay" />} />
//           <Route path="settings" element={<ComingSoon title="Settings" />} />
//         </Route>
//       </Route>
//       <Route path="*" element={<Navigate to="/" replace />} />
//     </Routes>
//   );
// }

import { Routes, Route, Navigate } from "react-router-dom";
import ProtectedRoute from "./components/ProtectedRoute";
import MainLayout from "./layouts/MainLayout";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Patients from "./pages/Patients";
import PatientDetails from "./pages/PatientDetails";
import PatientReports from "./pages/PatientReports";
import ComingSoon from "./pages/ComingSoon";
import AddPatient from "./pages/AddPatient";
import HistoricalReplay from "./pages/HistoricalReplay";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<MainLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="patients" element={<Patients />} />
          <Route path="patients/:patientId" element={<PatientDetails />} />
          <Route path="patients/:patientId/shap" element={<ComingSoon title="SHAP Explainability" />} />
          <Route path="patients/:patientId/reports" element={<PatientReports />} />
          <Route path="replay/:patientId" element={<ComingSoon title="Historical Replay" />} />
          <Route path="/patients/new" element={<AddPatient />} />
          <Route path="/replay" element={<HistoricalReplay />} />
          <Route path="/settings" element={<Settings />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}