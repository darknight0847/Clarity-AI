import React, { useState, useEffect } from 'react';
import { 
  Layers, Database, AlertTriangle, Activity, CheckCircle2, 
  Sparkles, Zap, Clock, ShieldAlert, ChevronRight, Terminal, LogOut, User
} from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend } from 'recharts';
import VectorClusterGraph3D from './components/VectorClusterGraph3D';
import LoginPage from './components/LoginPage';

// Single source of truth for the backend API URL.
const API_BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

export default function App() {
  const [clusters, setClusters] = useState([]);
  const [feed, setFeed] = useState([]);
  const [analytics, setAnalytics] = useState([]);
  const [isFetching, setIsFetching] = useState(true);
  const [activeTab, setActiveTab] = useState("clusters");

  // Auth state — read from localStorage on initial mount for session persistence
  const [token, setToken] = useState(() => localStorage.getItem('clarity_token') || null);
  const [currentUser, setCurrentUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('clarity_user')) || null; } catch { return null; }
  });

  // Simulator states
  const [simText, setSimText] = useState("");
  const [simulating, setSimulating] = useState(false);

  // Helper: builds the Authorization header for every protected fetch call
  const authHeaders = () => ({
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`
  });

  // Helper: handle 401 — token expired or invalid → force re-login
  const handleUnauthorized = () => {
    localStorage.removeItem('clarity_token');
    localStorage.removeItem('clarity_user');
    setToken(null);
    setCurrentUser(null);
  };

  const handleLoginSuccess = (newToken, user) => {
    setToken(newToken);
    setCurrentUser(user);
  };

  const handleLogout = () => {
    localStorage.removeItem('clarity_token');
    localStorage.removeItem('clarity_user');
    setToken(null);
    setCurrentUser(null);
  };

  // If not authenticated, render the Login page instead of the dashboard
  if (!token) {
    return <LoginPage onLoginSuccess={handleLoginSuccess} />;
  }

  const fetchLiveDashboardData = async () => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/dashboard/clusters`, {
        headers: authHeaders()
      });
      if (response.status === 401) { handleUnauthorized(); return; }
      if (response.ok) {
        const data = await response.json();
        setClusters(data.clusters || []);
        setFeed(data.feed || []);
        if (data.analytics && data.analytics.length > 0) {
          setAnalytics(data.analytics);
        }
      }
      setIsFetching(false);
    } catch (error) {
      console.error("Failed to sync backend details:", error);
    }
  };

  useEffect(() => {
    fetchLiveDashboardData();
    const interval = setInterval(fetchLiveDashboardData, 2000); // Poll fast (2s) for the stress test!
    return () => clearInterval(interval);
  }, []);

  const handleEscalate = async (clusterId) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/dashboard/clusters/${clusterId}/escalate`, {
        method: "POST",
        headers: authHeaders()
      });
      if (response.status === 401) { handleUnauthorized(); return; }
      if (response.ok) fetchLiveDashboardData();
    } catch (err) {
      console.error("Failed to escalate cluster:", err);
    }
  };

  const handleResolve = async (clusterId) => {
    try {
      const response = await fetch(`${API_BASE}/api/v1/dashboard/clusters/${clusterId}/resolve`, {
        method: "POST",
        headers: authHeaders()
      });
      if (response.status === 401) { handleUnauthorized(); return; }
      if (response.ok) fetchLiveDashboardData();
    } catch (err) {
      console.error("Failed to resolve cluster:", err);
    }
  };

  const handleSimulate = async () => {
    if (!simText.trim()) return;
    setSimulating(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/dashboard/simulate`, {
        method: "POST",
        headers: authHeaders(),
        body: JSON.stringify({ text: simText })
      });
      if (response.status === 401) { handleUnauthorized(); return; }
      if (response.ok) {
        fetchLiveDashboardData();
        setSimText("");
      }
    } catch (err) {
      console.error("Failed to simulate ticket:", err);
    } finally {
      setSimulating(false);
    }
  };

  // Dynamic calculations for KPI cards
  const totalTickets = analytics.reduce((sum, item) => sum + (item.volume || 0), 0);
  const activeClustersCount = clusters.length;
  
  const totalClusteredTickets = clusters.reduce((sum, c) => sum + (c.ticketCount || 0), 0);
  const deduplicationRate = totalTickets > 0 
    ? ((totalClusteredTickets / totalTickets) * 100).toFixed(1) 
    : "0.0";

  const urgencyIndex = totalTickets > 0 
    ? (0.72 + (totalClusteredTickets / (totalTickets * 2))).toFixed(2)
    : "0.00";

  return (
    <div className="min-h-screen bg-[#0A0F1C] text-slate-300 font-sans selection:bg-indigo-500/30">
      
      {/* --- HEADER --- */}
      <header className="flex justify-between items-center px-8 py-5 border-b border-slate-800/60 bg-[#0D1326]/50 backdrop-blur-md">
        <div className="flex items-center gap-4">
          <div className="bg-gradient-to-br from-indigo-500 to-purple-600 p-2 rounded-xl shadow-lg shadow-indigo-500/20">
            <Layers className="text-white" size={24} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight">ClarityAI</h1>
            <p className="text-xs text-indigo-300/70 font-semibold tracking-widest uppercase mt-0.5">Operations Hub</p>
          </div>
        </div>

        {/* Center Alert Banner */}
        <div className="hidden lg:flex items-center gap-2 bg-[#131B2F] border border-slate-700/50 rounded-full px-4 py-1.5 animate-pulse">
          <div className="w-2 h-2 rounded-full bg-emerald-400"></div>
          <span className="text-sm text-slate-300 font-medium">Alert: Systems Operational. Vector ingestion pipeline active.</span>
        </div>

        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 text-slate-400 text-sm font-medium border border-slate-800 bg-[#131B2F] px-3 py-1.5 rounded-lg">
            <Clock size={16} /> Telemetry: {isFetching ? "Syncing..." : "Live"}
          </div>
          <div className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-sm font-bold shadow-md transition-colors ${
            activeClustersCount > 0 
              ? "bg-rose-500/10 border border-rose-500/20 text-rose-400 shadow-[0_0_15px_rgba(244,63,94,0.1)]" 
              : "bg-emerald-500/10 border border-emerald-500/20 text-emerald-400"
          }`}>
            <div className={`w-2 h-2 rounded-full ${activeClustersCount > 0 ? "bg-rose-500" : "bg-emerald-500"}`}></div> 
            {activeClustersCount > 0 ? "Action Required" : "System Healthy"}
          </div>
          {/* User info + Logout */}
          {currentUser && (
            <div className="flex items-center gap-3 border-l border-slate-800 pl-4">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-full bg-indigo-500/20 border border-indigo-500/30 flex items-center justify-center">
                  <User size={12} className="text-indigo-400" />
                </div>
                <div>
                  <p className="text-xs font-bold text-white">{currentUser.username}</p>
                  <p className="text-[10px] text-slate-500 uppercase tracking-wider">{currentUser.role}</p>
                </div>
              </div>
              <button
                id="logout-button"
                onClick={handleLogout}
                className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-rose-400 transition-colors px-2 py-1.5 rounded-lg hover:bg-rose-500/10 border border-transparent hover:border-rose-500/20 cursor-pointer"
                title="Sign out"
              >
                <LogOut size={13} />
                Logout
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="p-8 max-w-[1600px] mx-auto">
        
        {/* --- KPI CARDS ROW --- */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
          <KPICard title="TOTAL TICKETS" value={totalTickets.toLocaleString()} subtext="↗ Database total" icon={<Database size={20}/>} color="text-indigo-400" subtextColor="text-emerald-400" />
          <KPICard title="ACTIVE CLUSTERS" value={activeClustersCount.toString()} subtext="Pending engineering reviews" icon={<AlertTriangle size={20}/>} color="text-amber-400" subtextColor="text-slate-400" />
          <KPICard title="DEDUPLICATION RATE" value={`${deduplicationRate}%`} subtext="Saved duplicate tickets" icon={<Layers size={20}/>} color="text-emerald-400" subtextColor="text-emerald-400" />
          <KPICard title="URGENCY INDEX" value={urgencyIndex} subtext="Critical thresholds metric" icon={<Activity size={20}/>} color="text-rose-400" subtextColor="text-rose-500" />
        </div>

        {/* --- TABS --- */}
        <div className="flex gap-8 border-b border-slate-800/60 mb-8">
          <Tab text="Active Systemic Clusters" active={activeTab === "clusters"} onClick={() => setActiveTab("clusters")} />
          <Tab text="Analytics & Pipeline Trends" active={activeTab === "analytics"} onClick={() => setActiveTab("analytics")} />
          <Tab text="Telemetry Ingestion & Simulation" active={activeTab === "simulation"} onClick={() => setActiveTab("simulation")} />
        </div>

        {/* --- MAIN GRID --- */}
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
          
          {/* LEFT COLUMN: Clusters Matrix / Analytics Tab / Ingestion Simulator Tab */}
          <div className="xl:col-span-2 space-y-6">
            {activeTab === "clusters" && (
              <>
                <div className="flex justify-between items-end mb-2">
                  <div>
                    <h2 className="text-xl font-bold text-white">Systemic Clusters Matrix</h2>
                    <p className="text-sm text-slate-400 mt-1">FAISS-deduplicated groupings of ongoing operational issues.</p>
                  </div>
                  <span className="text-sm text-slate-500">Total Clusters: {activeClustersCount}</span>
                </div>

                {clusters.length === 0 ? (
                  <div className="text-center p-16 bg-[#131B2F]/40 border border-slate-800/80 rounded-2xl border-dashed text-slate-400 italic">
                    <AlertTriangle size={36} className="text-amber-500 mx-auto mb-4 opacity-70" />
                    No active systemic clusters detected in current database window.
                    <p className="text-xs text-slate-500 mt-2 not-italic">Use the "Telemetry Ingestion & Simulation" tab to inject live complaints and trigger cluster creation!</p>
                  </div>
                ) : (
                  clusters.map((cluster) => (
                    <ClusterCard 
                      key={cluster.id} 
                      cluster={cluster} 
                      onEscalate={() => handleEscalate(cluster.id)} 
                      onResolve={() => handleResolve(cluster.id)} 
                    />
                  ))
                )}
              </>
            )}

            {activeTab === "analytics" && (
              <div className="space-y-6">
                <div className="bg-[#131B2F] border border-slate-800/80 p-8 rounded-2xl shadow-xl">
                  <div className="mb-6">
                    <h2 className="text-xl font-bold text-white flex items-center gap-2">
                      <Activity className="text-indigo-400" size={22} /> System Volume Analytics
                    </h2>
                    <p className="text-sm text-slate-400 mt-1">Real-time dynamic category distribution driven by NLP</p>
                  </div>
                  
                  <div className="flex justify-center w-full py-6 bg-[#0D1326]/50 rounded-xl border border-slate-800/50 p-4">
                    <BarChart width={700} height={350} data={analytics}>
                      <XAxis dataKey="name" stroke="#94a3b8" tick={{ fontSize: 12, fill: '#cbd5e1' }} interval={0} angle={-15} textAnchor="end" />
                      <YAxis stroke="#94a3b8" />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', color: '#fff' }} cursor={{ fill: '#1e293b' }} />
                      <Bar dataKey="volume" fill="#6366f1" name="Total Tickets" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </div>
                </div>

                <VectorClusterGraph3D clusters={clusters} />
              </div>
            )}

            {activeTab === "simulation" && (
              <div className="bg-[#131B2F] border border-slate-800/80 p-8 rounded-2xl shadow-xl space-y-6">
                <div>
                  <h2 className="text-xl font-bold text-white mb-1 flex items-center gap-2">
                    <Terminal className="text-emerald-400" size={22} /> Telemetry Ingestion Simulator
                  </h2>
                  <p className="text-sm text-slate-400">Directly inject customer complaints into the live vector deduplication pipeline.</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4">
                  <div className="space-y-4">
                    <div className="col-span-full md:col-span-1">
                      <label className="block text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">Complaint Text</label>
                      <textarea
                        rows={4}
                        value={simText}
                        onChange={(e) => setSimText(e.target.value)}
                        placeholder="Type customer complaint..."
                        className="w-full bg-[#0D1326]/50 border border-slate-800 rounded-xl p-4 text-sm text-white focus:outline-none focus:border-indigo-500 transition-all font-mono"
                      />
                    </div>

                    <button
                      onClick={handleSimulate}
                      disabled={simulating || !simText.trim()}
                      className="w-full bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-400 hover:to-purple-500 text-white font-bold py-3 rounded-xl transition-all shadow-lg shadow-indigo-500/25 disabled:opacity-50 flex items-center justify-center gap-2 cursor-pointer"
                    >
                      <Zap size={18} /> {simulating ? "Injecting Event..." : "Inject Simulated Ticket"}
                    </button>
                  </div>

                  <div className="bg-[#0D1326]/40 border border-slate-800/80 rounded-xl p-6 space-y-4">
                    <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
                      <Sparkles size={16} className="text-amber-400" /> Pipeline Behavior Details
                    </h3>
                    <ul className="text-xs text-slate-400 space-y-3 leading-relaxed list-disc pl-4">
                      <li><strong>Real-time Clustering:</strong> Adding tickets to a specific channel will search active open clusters. If a cluster contains semantic similarity, the ticket is clustered.</li>
                      <li><strong>GenAI Auto-Synthesis:</strong> If a cluster hits <span className="text-indigo-400 font-bold">3 tickets</span>, the Decision Engine automatically escalates it and generates a root-cause summary.</li>
                      <li><strong>Instant Visual Feedback:</strong> Simulating tickets immediately updates the counts on the KPI cards and shifts the charts.</li>
                    </ul>
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* RIGHT COLUMN: Live Activity Feed */}
          <div className="xl:col-span-1 border border-slate-800/60 bg-[#0D1326]/30 rounded-2xl p-6 shadow-2xl relative overflow-hidden flex flex-col max-h-[800px]">
            <div className="flex justify-between items-center mb-6">
              <div>
                <h2 className="text-lg font-bold text-white flex items-center gap-2">
                  <Activity size={20} className="text-emerald-400" /> Live Activity Feed
                </h2>
                <p className="text-xs text-slate-400 mt-1">Real-time incoming complaints log</p>
              </div>
              <span className="text-xs bg-slate-800/50 border border-slate-700 text-slate-300 px-2 py-1 rounded">{feed.length} Active Logs</span>
            </div>

            {/* Glowing scrollbar edge effect */}
            <div className="absolute right-1 top-24 bottom-6 w-1 bg-gradient-to-b from-emerald-500/20 to-transparent rounded-full"></div>

            <div className="space-y-4 pr-3 overflow-y-auto flex-1 custom-scrollbar">
              {feed.length === 0 ? (
                <div className="text-center p-8 text-slate-500 italic text-sm">
                  Waiting for incoming tickets...
                </div>
              ) : (
                feed.map((item, idx) => (
                  <FeedItem key={idx} item={item} />
                ))
              )}
            </div>

            {/* Terminal Footer */}
            <div className="mt-6 pt-4 border-t border-slate-800/60 flex justify-between items-center text-xs text-slate-500 font-mono">
              <span className="flex items-center gap-2"><Terminal size={12}/> Vector Store Telemetry</span>
              <span>v1.0.2 Gateway</span>
            </div>
          </div>
        </div>
      </main>

      {/* --- FOOTER --- */}
      <footer className="border-t border-slate-800/60 mt-12 py-6 px-8 flex justify-between items-center text-xs text-slate-500">
        <p>© 2026 ClarityAI Systems. Internal Operations Dashboard.</p>
        <div className="flex gap-4">
          <a href="#" className="hover:text-slate-300 transition">Privacy Policy</a>
          <a href="#" className="hover:text-slate-300 transition">Security Audit</a>
          <a href="#" className="hover:text-slate-300 transition">SLA Telemetry</a>
        </div>
      </footer>
    </div>
  );
}

/* --- REUSABLE SUB-COMPONENTS --- */

function KPICard({ title, value, subtext, icon, color, subtextColor }) {
  return (
    <div className="bg-[#131B2F] border border-slate-800/80 rounded-2xl p-6 shadow-lg relative overflow-hidden group">
      <div className={`absolute top-0 right-0 w-32 h-32 bg-gradient-to-bl from-current to-transparent opacity-5 rounded-bl-full ${color}`}></div>
      <div className="flex justify-between items-start mb-4">
        <h3 className="text-xs font-bold text-slate-400 tracking-wider">{title}</h3>
        <div className={`p-2 rounded-lg bg-slate-800/50 ${color}`}>{icon}</div>
      </div>
      <div className="text-4xl font-extrabold text-white mb-2">{value}</div>
      <div className={`text-sm ${subtextColor} font-medium`}>{subtext}</div>
    </div>
  );
}

function Tab({ text, active, onClick }) {
  return (
    <div 
      onClick={onClick}
      className={`pb-4 text-sm font-semibold cursor-pointer transition-colors relative ${active ? 'text-indigo-400' : 'text-slate-500 hover:text-slate-300'}`}
    >
      {text}
      {active && <div className="absolute bottom-0 left-0 right-0 h-0.5 bg-indigo-500 shadow-[0_0_10px_rgba(99,102,241,0.5)]"></div>}
    </div>
  );
}

function ClusterCard({ cluster, onEscalate, onResolve }) {
  const isEscalated = cluster.status === "Escalated_to_Engineering";
  
  return (
    <div className={`p-6 rounded-2xl border bg-[#131B2F] shadow-xl transition-all ${isEscalated ? 'border-rose-500/30 shadow-[0_0_30px_rgba(244,63,94,0.05)]' : 'border-slate-800/80'}`}>
      <div className="flex justify-between items-start mb-4">
        <div className="flex items-center gap-3">
          <span className="bg-slate-800/80 border border-slate-700 text-slate-300 text-xs px-2.5 py-1 rounded-md font-mono">Cluster #{cluster.id}</span>
          {isEscalated ? (
            <span className="bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs px-2.5 py-1 rounded-md font-bold animate-pulse">Escalated to Engineering</span>
          ) : cluster.status === "Pending_Authorization" ? (
            <span className="bg-amber-500/10 border border-amber-500/20 text-amber-400 text-xs px-2.5 py-1 rounded-md font-bold animate-pulse">Pending Authorization</span>
          ) : (
            <span className="bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs px-2.5 py-1 rounded-md font-bold">Open</span>
          )}
        </div>
        <div className="text-right">
          <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider mb-1">Frequency Count</div>
          <div className="text-3xl font-black text-white">{cluster.ticketCount}</div>
        </div>
      </div>

      <h3 className="text-xl font-bold text-white mb-6">{cluster.name}</h3>

      <div className="mb-6">
        <div className="flex items-center gap-2 text-indigo-400 font-bold mb-3 text-xs tracking-widest uppercase">
          <Sparkles size={14} /> GenAI Root Cause Synthesis
        </div>
        <p className={`text-sm leading-relaxed max-w-4xl p-4 rounded-xl border font-mono ${
          isEscalated 
            ? "text-slate-300 bg-[#0D1326]/60 border-rose-500/20" 
            : "text-slate-500 italic bg-[#0D1326]/30 border-slate-800/50"
        }`}>
          {cluster.llmReport}
        </p>
        {isEscalated && (
          <div className="mt-4 flex items-center gap-3">
            <span className="bg-rose-500/20 text-rose-400 text-[10px] px-2 py-0.5 rounded font-bold uppercase tracking-wider border border-rose-500/30">Action Required</span>
            <span className="text-sm text-slate-400">Escalated pipeline triggered. Automated alert dispatched to developers.</span>
          </div>
        )}
      </div>

      <div className="flex gap-3">
        {!isEscalated && (
          <button 
            onClick={onEscalate}
            disabled={cluster.ticketCount < 3}
            className={`px-4 py-2 rounded-lg text-sm font-bold flex items-center gap-2 transition-colors ${cluster.ticketCount >= 3 ? 'bg-amber-500 hover:bg-amber-400 text-amber-950 shadow-[0_0_15px_rgba(245,158,11,0.3)] cursor-pointer' : 'bg-slate-800 text-slate-600 border border-slate-700 cursor-not-allowed opacity-70'}`}
            title={cluster.ticketCount < 3 ? "Requires 3 tickets to unlock synthesis" : ""}
          >
            <Zap size={16}/> {cluster.status === "Pending_Authorization" ? "Authorize GenAI Synthesis" : "Trigger GenAI Synthesis"}
          </button>
        )}
        <button 
          onClick={onResolve}
          className="bg-slate-800 hover:bg-slate-700 border border-slate-700 text-white px-4 py-2 rounded-lg text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer"
        >
          <CheckCircle2 size={16} className="text-slate-400"/> Resolve & Close Cluster
        </button>
      </div>
    </div>
  );
}

function FeedItem({ item }) {
  const isHighMatch = item.matchType === 'high';
  
  return (
    <div className="p-4 rounded-xl bg-[#131B2F]/50 border border-slate-800/80 hover:border-slate-700 transition-colors">
      <div className="flex justify-between items-center mb-3">
        <span className="text-indigo-400 text-xs font-mono font-bold">{item.id}</span>
        <div className="flex items-center gap-3">
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider ${
            item.category === 'UPI' ? 'bg-indigo-500/10 text-indigo-400 border border-indigo-500/20' : 
            item.category === 'Cards' ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20' : 
            'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
          }`}>
            {item.category}
          </span>
          <span className="text-xs text-slate-500 font-mono">{item.time}</span>
        </div>
      </div>
      
      <p className="text-sm text-slate-300 italic mb-4 line-clamp-2">
        {item.text}
      </p>
      
      <div className="flex justify-between items-center text-xs">
        <span className="text-slate-500 font-medium">FAISS Similarity Match</span>
        <span className={`px-2 py-1 rounded font-medium border ${
          isHighMatch ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20' : 'bg-rose-500/10 text-rose-400 border-rose-500/20'
        }`}>
          {item.match}
        </span>
      </div>
    </div>
  );
}