import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Home from './pages/Home';
import Leads from './pages/Leads';
import LeadDetail from './pages/LeadDetail';
import Review from './pages/Review';
import Conversations from './pages/Conversations';
import Calls from './pages/Calls';
import Runs from './pages/Runs';
import Settings from './pages/Settings';
import Plans from './pages/Plans';
import PlanDetail from './pages/PlanDetail';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/leads" element={<Leads />} />
          <Route path="/leads/:id" element={<LeadDetail />} />
          <Route path="/review" element={<Review />} />
          <Route path="/conversations" element={<Conversations />} />
          <Route path="/calls" element={<Calls />} />
          <Route path="/runs" element={<Runs />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/plans" element={<Plans />} />
          <Route path="/plans/:id" element={<PlanDetail />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
