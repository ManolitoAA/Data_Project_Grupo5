import TeacherProgress from './TeacherProgress.jsx'
import AdminPanel from './AdminPanel.jsx'

const DEFAULT_TEACHER_CODE = 'PN-7K3QX9'

export default function App() {
  const params = new URLSearchParams(window.location.search)
  if (params.get('vista') === 'admin') return <AdminPanel />
  return (
    <TeacherProgress
      teacherCode={params.get('codigo') || DEFAULT_TEACHER_CODE}
      isTeamView={params.get('vista') === 'equipo'}
    />
  )
}
