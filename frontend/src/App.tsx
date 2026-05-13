import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/Layout'
import QueryPage from '@/pages/QueryPage'
import DocumentsPage from '@/pages/DocumentsPage'
import AddManualPage from '@/pages/AddManualPage'
import SettingsPage from '@/pages/SettingsPage'
import SupportPage from '@/pages/SupportPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Navigate to="/query" replace />} />
          <Route path="/query" element={<QueryPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/documents/add" element={<AddManualPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/support" element={<SupportPage />} />
          <Route path="*" element={
            <div className="flex flex-col items-center justify-center flex-1 gap-4 text-on-surface-variant">
              <span className="material-symbols-outlined text-6xl text-primary">search_off</span>
              <h2 className="text-2xl font-bold text-primary">Page Not Found</h2>
              <p className="text-sm">The page you're looking for doesn't exist.</p>
            </div>
          } />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
