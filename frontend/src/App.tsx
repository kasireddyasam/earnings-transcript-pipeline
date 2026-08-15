import { useEffect, useState } from "react";
import { getGrid } from "./api";

function App() {
  const [status, setStatus] = useState("loading...");

  useEffect(() => {
    getGrid("533339")
      .then((data) => setStatus(`✅ Loaded ${data.company.canonical_name}: ${data.quarters.length} quarters`))
      .catch((err) => setStatus(`❌ ${err.message}`));
  }, []);

  return <div style={{ padding: 40, fontFamily: "sans-serif" }}>{status}</div>;
}

export default App;