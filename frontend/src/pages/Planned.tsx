import { Link } from "react-router-dom";

export default function Planned({ title, version, text }: { title: string; version: string; text: string }) {
  return (
    <section>
      <h1>{title}</h1>
      {version && <p><span className="badge">Planned for {version}</span></p>}
      <p>{text}</p>
      <p><Link to="/">Go to the ingredient library</Link></p>
    </section>
  );
}
