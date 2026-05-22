import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, Plus, Search } from 'lucide-react'
import api from '../api/client'
import { Patient } from '../api/types'
import RiskBadge from '../components/RiskBadge'
import toast from 'react-hot-toast'

export default function PatientsPage() {
  const navigate = useNavigate()
  const [patients, setPatients] = useState<Patient[]>([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)

  const fetchPatients = () => {
    setLoading(true)
    api.get(`/patients${search ? `?search=${search}` : ''}`)
      .then((r) => setPatients(r.data))
      .finally(() => setLoading(false))
  }

  useEffect(() => { fetchPatients() }, [search])

  const getAge = (dob: string | null) => {
    if (!dob) return '—'
    const birth = new Date(dob)
    const age = Math.floor((Date.now() - birth.getTime()) / (365.25 * 24 * 60 * 60 * 1000))
    return `${age}y`
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="flex items-center gap-2 text-2xl font-bold text-white">
            <User size={24} className="text-blue-600" />
            Patients
          </h2>
          <p className="text-gray-400 text-sm mt-1">Search and manage patient medication profiles</p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          aria-label="Create new patient"
          className="flex items-center gap-1.5 bg-blue-700 hover:bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1"
        >
          <Plus size={16} />
          New Patient
        </button>
      </div>

      {/* Search */}
      <div className="relative">
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by name or MRN..."
          className="w-full max-w-md bg-gray-900 border border-gray-700 rounded-lg pl-10 pr-4 py-2.5 text-sm text-gray-200 focus:outline-none focus:border-blue-600"
        />
        <Search size={14} className="absolute left-3 top-3 text-gray-500" />
      </div>

      {/* Table */}
      <div className="bg-gray-900 rounded-xl border border-gray-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-gray-800 text-gray-500 text-xs uppercase">
              <th className="text-left px-5 py-3">MRN</th>
              <th className="text-left px-5 py-3">Name</th>
              <th className="text-left px-5 py-3">Age</th>
              <th className="text-left px-5 py-3">eGFR</th>
              <th className="text-left px-5 py-3">Child-Pugh</th>
              <th className="text-left px-5 py-3">Risk Band</th>
              <th className="text-left px-5 py-3">Added</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800">
            {loading ? (
              <tr><td colSpan={7} className="px-5 py-8 text-center text-gray-600">Loading...</td></tr>
            ) : patients.length === 0 ? (
              <tr><td colSpan={7} className="px-5 py-8 text-center text-gray-600">No patients found</td></tr>
            ) : (
              patients.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => navigate(`/patients/${p.id}`)}
                  className="hover:bg-gray-800/50 cursor-pointer transition-colors"
                >
                  <td className="px-5 py-3 font-mono text-gray-400 text-xs">{p.mrn}</td>
                  <td className="px-5 py-3 text-gray-200 font-medium">{p.full_name}</td>
                  <td className="px-5 py-3 text-gray-400">{getAge(p.dob)}</td>
                  <td className="px-5 py-3 text-gray-400">{p.egfr ? `${p.egfr} mL/min` : '—'}</td>
                  <td className="px-5 py-3 text-gray-400">{p.child_pugh_class ?? '—'}</td>
                  <td className="px-5 py-3">
                    {p.risk_band ? <RiskBadge band={p.risk_band} /> : <span className="text-gray-600">—</span>}
                  </td>
                  <td className="px-5 py-3 text-gray-500 text-xs">{new Date(p.created_at).toLocaleDateString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {showCreate && (
        <CreatePatientModal
          onClose={() => setShowCreate(false)}
          onCreated={() => { setShowCreate(false); fetchPatients() }}
        />
      )}
    </div>
  )
}

function CreatePatientModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    mrn: '',
    full_name: '',
    dob: '',
    weight_kg: '',
    egfr: '',
    child_pugh_class: '',
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      await api.post('/patients', {
        mrn: form.mrn,
        full_name: form.full_name,
        dob: form.dob || null,
        weight_kg: form.weight_kg ? parseFloat(form.weight_kg) : null,
        egfr: form.egfr ? parseFloat(form.egfr) : null,
        child_pugh_class: form.child_pugh_class || null,
      })
      toast.success('Record created successfully')
      onCreated()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } }
      const msg = e.response?.data?.detail ?? 'Failed to create patient'
      setError(msg)
      toast.error('Something went wrong. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 rounded-2xl border border-gray-700 p-6 w-full max-w-md">
        <h2 className="text-lg font-bold text-white mb-4">New Patient</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <Field label="MRN *" name="mrn" value={form.mrn} onChange={handleChange} required placeholder="MRN-2025-001" />
          <Field label="Full Name *" name="full_name" value={form.full_name} onChange={handleChange} required placeholder="John Doe" />
          <Field label="Date of Birth" name="dob" type="date" value={form.dob} onChange={handleChange} />
          <div className="grid grid-cols-2 gap-3">
            <Field label="Weight (kg)" name="weight_kg" type="number" value={form.weight_kg} onChange={handleChange} placeholder="70" />
            <Field label="eGFR (mL/min)" name="egfr" type="number" value={form.egfr} onChange={handleChange} placeholder="90" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Child-Pugh Class</label>
            <select name="child_pugh_class" value={form.child_pugh_class} onChange={handleChange}
              className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600">
              <option value="">Not assessed</option>
              <option value="A">A (Mild)</option>
              <option value="B">B (Moderate)</option>
              <option value="C">C (Severe)</option>
            </select>
          </div>
          {error && <div className="text-red-400 text-sm">{error}</div>}
          <div className="flex gap-3 pt-2">
            <button type="button" onClick={onClose} className="flex-1 bg-gray-800 hover:bg-gray-700 text-gray-300 py-2 rounded-lg text-sm transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">Cancel</button>
            <button type="submit" disabled={loading} className="flex-1 bg-blue-700 hover:bg-blue-600 disabled:opacity-50 text-white py-2 rounded-lg text-sm font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1">
              {loading ? 'Creating...' : 'Create Patient'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function Field({ label, name, value, onChange, required, placeholder, type = 'text' }: {
  label: string; name: string; value: string; onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  required?: boolean; placeholder?: string; type?: string
}) {
  return (
    <div>
      <label className="block text-xs text-gray-400 mb-1">{label}</label>
      <input
        name={name} type={type} value={value} onChange={onChange} required={required} placeholder={placeholder}
        className="w-full bg-gray-800 border border-gray-700 rounded-lg px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-600"
      />
    </div>
  )
}
