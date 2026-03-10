import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AdminProvider } from './contexts/AdminContext';
import { useAdmin } from './hooks/useAdmin';
import AdminLoginPage from './pages/admin/AdminLoginPage';
import OverviewManagementPage from './pages/admin/OverviewManagementPage';
import DataDictionaryManagementPage from './pages/admin/DataDictionaryManagementPage';
import MessageManagementPage from './pages/admin/MessageManagementPage';
import RechargeRecordManagementPage from './pages/admin/RechargeRecordManagementPage';
import WithdrawRecordManagementPage from './pages/admin/WithdrawRecordManagementPage';
import UserManagementPage from './pages/admin/UserManagementPage';
import UserStrategyManagementPage from './pages/admin/UserStrategyManagementPage';
import UserStatisticsManagementPage from './pages/admin/UserStatisticsManagementPage';
import StrategyConfigPage from './pages/admin/StrategyConfigPage';
import CoinInfoManagementPage from './pages/admin/CoinInfoManagementPage';
import './App.css';

// 管理员受保护的路由组件
function AdminProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading } = useAdmin();
  
  // 加载中显示空白或加载指示器
  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <svg className="animate-spin h-8 w-8 text-indigo-500" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
        </svg>
      </div>
    );
  }
  
  if (!isAuthenticated) {
    return <Navigate to="/admin/login" replace />;
  }
  
  return <>{children}</>;
}

function App() {
  return (
    <BrowserRouter>
      <AdminProvider>
        <Routes>
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route 
            path="/admin/dashboard" 
            element={
              <AdminProtectedRoute>
                <Navigate to="/admin/overview" replace />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/overview" 
            element={
              <AdminProtectedRoute>
                <OverviewManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/messages" 
            element={
              <AdminProtectedRoute>
                <MessageManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/recharge-records" 
            element={
              <AdminProtectedRoute>
                <RechargeRecordManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/withdraw-records" 
            element={
              <AdminProtectedRoute>
                <WithdrawRecordManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/users" 
            element={
              <AdminProtectedRoute>
                <UserManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/user-strategies" 
            element={
              <AdminProtectedRoute>
                <UserStrategyManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/user-statistics" 
            element={
              <AdminProtectedRoute>
                <UserStatisticsManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/strategy-config" 
            element={
              <AdminProtectedRoute>
                <StrategyConfigPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/coin-info" 
            element={
              <AdminProtectedRoute>
                <CoinInfoManagementPage />
              </AdminProtectedRoute>
            } 
          />
          <Route 
            path="/admin/data-dictionary" 
            element={
              <AdminProtectedRoute>
                <DataDictionaryManagementPage />
              </AdminProtectedRoute>
            } 
          />
          {/* 默认重定向 */}
          <Route path="/" element={<Navigate to="/admin/overview" replace />} />
          <Route path="*" element={<Navigate to="/admin/login" replace />} />
        </Routes>
      </AdminProvider>
    </BrowserRouter>
  );
}

export default App;
