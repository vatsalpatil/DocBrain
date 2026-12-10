/** Calm, slow-moving 3D-ish colour fields behind the whole app. Uses the active theme's colours; static when motion is reduced. */
export function Ambient() {
  return (
    <div aria-hidden="true" className="ambient">
      <div className="ambient-stage">
        <span className="orb o1" /><span className="orb o2" /><span className="orb o3" /><span className="orb o4" /><span className="orb o5" />
      </div>
    </div>
  )
}
