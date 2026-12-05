import { Outlet } from 'react-router-dom';
import Sidebar from './Sidebar';

export default function Layout() {
  return (
    <div className="min-h-screen bg-bg">
      <Sidebar />
      <main className="min-h-screen pt-[112px] md:ml-[220px] md:pt-0">
        <Outlet />
      </main>
    </div>
  );
}
