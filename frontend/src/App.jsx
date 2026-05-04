import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import Sidebar from './components/layout/Sidebar';
import TopBar from './components/layout/TopBar';
import ThreeBackground from './components/background/ThreeBackground';
import LiveFeed from './pages/LiveFeed';
import IncidentDetail from './pages/IncidentDetail';
import RCAForm from './pages/RCAForm';

const PAGE_TITLES = {
  '/': 'Live Incident Feed',
};

function getPageTitle(pathname) {
  if (PAGE_TITLES[pathname]) return PAGE_TITLES[pathname];
  if (pathname.match(/^\/incidents\/[^/]+\/rca$/)) return 'Root Cause Analysis';
  if (pathname.match(/^\/incidents\/[^/]+$/)) return 'Incident Detail';
  return 'IMS Dashboard';
}

function AppLayout() {
  const location = useLocation();
  const title = getPageTitle(location.pathname);

  return (
    <div className="app-layout">
      <ThreeBackground />
      <Sidebar />
      <div className="main-area">
        <TopBar title={title} />
        <main className="page-content">
          <Routes>
            <Route path="/" element={<LiveFeed />} />
            <Route path="/incidents/:id" element={<IncidentDetail />} />
            <Route path="/incidents/:id/rca" element={<RCAForm />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  );
}
