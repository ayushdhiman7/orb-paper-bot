import Jobs from "./pages/Jobs";

export default function App() {
  return (
    <div className="shell">
      <header className="top"><div className="brand"><b>Job</b><span>Radar</span></div></header>
      <main className="page">
        <h1>Today's best-fit jobs</h1>
        <Jobs />
        <footer className="foot">Fresh developer jobs, scored for you · interview questions are AI-made likely questions, not reported ones</footer>
      </main>
    </div>
  );
}
