// Logotipo de Percha (una percha), tomado del boceto.
export default function Marca({ className = '' }) {
  return (
    <svg
      className={className}
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M16 17v-2.2c0-1.4 1.2-2.3 2.5-3.2a3.6 3.6 0 1 0-5.7-3" />
      <path d="M16 17 3.5 25.5h25z" />
    </svg>
  )
}
