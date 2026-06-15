import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import Posts from './pages/Posts';
import PostDetail from './pages/PostDetail';
import Plans from './pages/Plans';
import PlanDetail from './pages/PlanDetail';
import Assets from './pages/Assets';
import Platforms from './pages/Platforms';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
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
