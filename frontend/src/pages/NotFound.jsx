import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <div className="page center column">
      <h1>Page not found</h1>
      <Link to="/" className="btn primary">Back to dashboard</Link>
    </div>
  )
}
