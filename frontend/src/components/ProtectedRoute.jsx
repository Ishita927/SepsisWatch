import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Loading } from "./Feedback";

export default function ProtectedRoute() {
  const { user, loading } = useAuth();
  if (loading) return <Loading text="Checking session..." />;
  return user ? <Outlet /> : <Navigate to="/login" replace />;
}