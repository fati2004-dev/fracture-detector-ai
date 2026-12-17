import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { getHealth } from '../api'
import { BoneIcon, FolderIcon, HomeIcon, InfoIcon, ScanIcon } from './Icons'

const NAV = [
  { to: '/', label: 'Dashboard', icon: HomeIcon, end: true },
  { to: '/analyze', label: 'New Analysis', icon: ScanIcon },
  { to: '/studies', label: 'Patient Studies', icon: FolderIcon },
  { to: '/about', label: 'About & Safety', icon: InfoIcon },
]

export default function Layout() {
  const [health, setHealth] = useState(null)

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth({ ready: false, engine: 'Backend offline' }))
  }, [])

  return (
    <div className="shell">
      <aside className="sidebar no-print">
        <div className="brand">
          <span className="brand-mark"><BoneIcon width={22} height={22} /></span>
          <div>
            <strong>OsteoScan AI</strong>
            <small>Fracture Detection</small>
          </div>
        </div>
        <nav>
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
              <Icon /> <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="engine-status">
          <span className={`dot ${health ? (health.ready ? 'ok' : 'bad') : ''}`} />
          <div>
            <small>Detection engine</small>
            <strong title={health?.engine}>{health ? (health.ready ? health.engine : 'Not available') : 'Checking…'}</strong>
          </div>
        </div>
      </aside>
      <main className="content">
        <Outlet context={{ health }} />
      </main>
    </div>
  )
}
