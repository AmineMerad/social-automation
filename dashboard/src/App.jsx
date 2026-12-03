import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Posts from './pages/Posts';
import PostDetail from './pages/PostDetail';
import Plans from './pages/Plans';
import PlanDetail from './pages/PlanDetail';
import Assets from './pages/Assets';
import Platforms from './pages/Platforms';
import Leads from './pages/Leads';
import LeadDetail from './pages/LeadDetail';
import Review from './pages/Review';
import Conversations from './pages/Conversations';
import Calls from './pages/Calls';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/leads" element={<Leads />} />
          <Route path="/leads/:id" element={<LeadDetail />} />
          <Route path="/review" element={<Review />} />
          <Route path="/conversations" element={<Conversations />} />
          <Route path="/calls" element={<Calls />} />
          <Route path="/posts" element={<Posts />} />
          <Route path="/posts/:id" element={<PostDetail />} />
          <Route path="/plans" element={<Plans />} />
          <Route path="/plans/:id" element={<PlanDetail />} />
          <Route path="/assets" element={<Assets />} />
          <Route path="/platforms" element={<Platforms />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
