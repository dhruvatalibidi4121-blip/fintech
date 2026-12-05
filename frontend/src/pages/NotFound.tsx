import { Link } from "react-router-dom"
import { Compass } from "lucide-react"

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md px-6 py-24 text-center">
      <span className="mx-auto grid size-14 place-items-center rounded-3xl bg-forest-50 text-forest-600">
        <Compass className="size-7" />
      </span>
      <p className="mt-5 font-display text-5xl font-extrabold text-forest-500">404</p>
      <h1 className="mt-2 font-display text-[26px] font-semibold text-heading">Page not found</h1>
      <p className="mt-2 text-sm text-muted">The page you’re looking for doesn’t exist or has moved.</p>
      <div className="mt-6 flex justify-center gap-3">
        <Link to="/" className="btn-primary">Go home</Link>
        <Link to="/dashboard" className="btn-secondary">Dashboard</Link>
      </div>
    </div>
  )
}
