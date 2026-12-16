import { lazy, Suspense, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import './app.css';
import { api } from './api';
import DashboardLayout from './components/DashboardLayout';
import PageTransition from './components/PageTransition';
import DailyPage from './pages/DailyPage';
import HomePage from './pages/HomePage';
import LoginPage from './pages/LoginPage';
import MonthlyPage from './pages/MonthlyPage';
import ReportsPage from './pages/ReportsPage';
import WeeklyAveragePricePage from './pages/WeeklyAveragePricePage';
import WeeklyComplainPage from './pages/WeeklyComplainPage';
import WeeklyPage from './pages/WeeklyPage';
import WeeklyVolumePage from './pages/WeeklyVolumePage';
import UsersPage from './pages/UsersPage';

const YearlyPage = lazy(() => import('./pages/YearlyPage'));
const IssuePage = lazy(() => import('./pages/IssuePage'));
const BudgetPage = lazy(() => import('./pages/BudgetPage'));
const SphPage = lazy(() => import('./pages/SphPage'));
const CooperationPage = lazy(() => import('./pages/CooperationPage'));

function DashboardAccess({ user, onLogout }) {
    const location = useLocation();
    if (user?.application === 'sph') {
        return <Navigate to="/sph" replace />;
    }
    if (!user && !['/', '/beranda'].includes(location.pathname)) {
        return <Navigate to="/login" replace />;
    }
    return (
        <DashboardLayout
            user={user || { role: 'public' }}
            onLogout={onLogout}
        />
    );
}

function SphAccess({ user, onLogout }) {
    if (!user) return <Navigate to="/login" replace />;
    if (
        user.application !== 'sph' ||
        (user.role !== 'admin' && user.sphRole !== 'commercial_head')
    ) {
        return <Navigate to="/beranda" replace />;
    }
    return (
        <Suspense fallback={<div className="app-loading">Memuat SPH CNG Reethau...</div>}>
            <PageTransition>
                <SphPage user={user} onLogout={onLogout} />
            </PageTransition>
        </Suspense>
    );
}

function App() {
    const [user, setUser] = useState(undefined);

    useEffect(() => {
        let active = true;
        api('/api/me')
            .then((profile) => active && setUser(profile))
            .catch(() => active && setUser(null));

        return () => {
            active = false;
        };
    }, []);

    if (user === undefined) {
        return <div className="app-loading">Memuat dashboard...</div>;
    }

    return (
        <BrowserRouter>
            <Routes>
                <Route
                    path="/login"
                    element={user ? <Navigate to={user.application === 'sph' ? '/sph' : '/beranda'} replace /> : (
                        <PageTransition>
                            <LoginPage onLogin={setUser} />
                        </PageTransition>
                    )}
                />
                <Route
                    path="/sph/*"
                    element={(
                        <SphAccess
                            user={user}
                            onLogout={() => setUser(null)}
                        />
                    )}
                />
                <Route
                    element={(
                        <DashboardAccess
                            user={user}
                            onLogout={() => setUser(null)}
                        />
                    )}
                >
                    <Route index element={<Navigate to="/beranda" replace />} />
                    <Route path="beranda" element={<HomePage />} />
                    {(user?.role === 'admin' || user?.role === 'user') && (
                        <>
                            <Route path="harian" element={<DailyPage />} />
                            <Route
                                path="issue"
                                element={(
                                    <Suspense fallback={<div className="app-loading">Memuat halaman Issue...</div>}>
                                        <IssuePage />
                                    </Suspense>
                                )}
                            />
                            <Route
                                path="budget"
                                element={(
                                    <Suspense fallback={<div className="app-loading">Memuat halaman Budget...</div>}>
                                        <BudgetPage />
                                    </Suspense>
                                )}
                            />
                            <Route
                                path="kerja-sama/pengajuan"
                                element={<Navigate to="/kerja-sama" replace />}
                            />
                            <Route
                                path="kerja-sama/masa-berlaku"
                                element={<Navigate to="/kerja-sama" replace />}
                            />
                            <Route
                                path="kerja-sama/*"
                                element={(
                                    <Suspense fallback={<div className="app-loading">Memuat halaman kerja sama...</div>}>
                                        <CooperationPage />
                                    </Suspense>
                                )}
                            />
                            <Route path="mingguan" element={<WeeklyPage />} />
                            <Route path="mingguan/volume" element={<WeeklyVolumePage />} />
                            {(user.role === 'admin' || user.role === 'user') && (
                                <Route path="mingguan/average-price" element={<WeeklyAveragePricePage />} />
                            )}
                            <Route path="mingguan/complain" element={<WeeklyComplainPage />} />
                            <Route path="bulanan" element={<MonthlyPage />} />
                            <Route
                                path="tahunan"
                                element={(
                                    <Suspense fallback={<div className="app-loading">Memuat halaman tahunan...</div>}>
                                        <YearlyPage />
                                    </Suspense>
                                )}
                            />
                            <Route path="laporan" element={<ReportsPage />} />
                            {user.role === 'admin' && (
                                <Route path="pengguna" element={<UsersPage />} />
                            )}
                        </>
                    )}
                </Route>
                <Route path="*" element={<Navigate to={user ? '/beranda' : '/login'} replace />} />
            </Routes>
        </BrowserRouter>
    );
}

const root = document.getElementById('app');

if (root) {
    createRoot(root).render(<App />);
}