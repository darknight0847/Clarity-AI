import React, { useRef, useState, useEffect } from 'react';
import { RotateCw, RotateCcw, Compass, Grid, Link, HelpCircle } from 'lucide-react';

export default function VectorClusterGraph3D({ clusters }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);

  // Interaction & camera state
  const [yaw, setYaw] = useState(0.8); // Camera yaw
  const [pitch, setPitch] = useState(0.4); // Camera pitch
  const [zoom, setZoom] = useState(1.0); // Camera zoom scale
  const [autoRotate, setAutoRotate] = useState(true);
  const [showGrid, setShowGrid] = useState(true);
  const [showVectors, setShowVectors] = useState(true);
  const [hoveredCluster, setHoveredCluster] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  // Refs for tracking interactive dragging without causing trigger-happy React renders
  const dragRef = useRef({ isDragging: false, startX: 0, startY: 0 });
  const timeRef = useRef(0);

  // Store computed 2D screen positions for mouse hover raycasting
  const screenPositionsRef = useRef([]);

  // Generate deterministic coordinates for clusters based on their ID
  const mappedClusters = React.useMemo(() => {
    return clusters.map((c, index) => {
      // Deterministic pseudo-random coordinates spread around the origin (0,0,0)
      const seed = c.id * 1000 + 42;
      const r = 80 + (seed % 90); // distance from center
      const theta = (seed % 360) * (Math.PI / 180); // azimuth angle
      const phi = ((seed % 120) + 30) * (Math.PI / 180); // elevation angle

      // Convert spherical to cartesian coords
      const x = r * Math.sin(phi) * Math.cos(theta);
      const y = r * Math.cos(phi) * 0.7; // flatten Y-axis slightly for aesthetic layout
      const z = r * Math.sin(phi) * Math.sin(theta);

      // Determine orbit configuration for tickets inside this cluster
      const orbits = Array.from({ length: Math.min(c.ticketCount, 12) }).map((_, i) => {
        return {
          radius: 18 + i * 5,
          speed: 0.015 + 0.015 / (i + 1),
          angleOffset: i * (Math.PI / 4) + (seed % 10),
          tiltX: Math.sin(i * 1.5) * 0.4,
          tiltZ: Math.cos(i * 1.5) * 0.4,
          id: i
        };
      });

      return {
        ...c,
        baseX: x,
        baseY: y,
        baseZ: z,
        orbits,
        color: c.status === "Escalated_to_Engineering" ? "#f43f5e" : "#f59e0b", // Red for Escalated, Amber for Open
        glowColor: c.status === "Escalated_to_Engineering" ? "rgba(244,63,94,0.4)" : "rgba(245,158,11,0.4)"
      };
    });
  }, [clusters]);

  // Handle Dragging / Rotation
  const handleMouseDown = (e) => {
    dragRef.current = {
      isDragging: true,
      startX: e.clientX,
      startY: e.clientY
    };
  };

  const handleMouseMove = (e) => {
    const rect = canvasRef.current?.getBoundingClientRect();
    if (!rect) return;

    if (dragRef.current.isDragging) {
      const dx = e.clientX - dragRef.current.startX;
      const dy = e.clientY - dragRef.current.startY;

      setYaw((prev) => prev + dx * 0.007);
      setPitch((prev) => Math.max(-Math.PI / 2.2, Math.min(Math.PI / 2.2, prev + dy * 0.007)));

      dragRef.current.startX = e.clientX;
      dragRef.current.startY = e.clientY;
    } else {
      // Raycasting check for hover
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      let found = null;
      let minDistance = 25; // Hover trigger pixel radius

      screenPositionsRef.current.forEach((node) => {
        const dist = Math.hypot(node.x - mouseX, node.y - mouseY);
        if (dist < minDistance) {
          found = node.cluster;
          minDistance = dist;
          setTooltipPos({ x: node.x, y: node.y - 15 });
        }
      });

      setHoveredCluster(found);
    }
  };

  const handleMouseUpOrLeave = () => {
    dragRef.current.isDragging = false;
  };

  // Zoom control
  const handleWheel = (e) => {
    e.preventDefault();
    setZoom((prev) => Math.max(0.4, Math.min(2.5, prev - e.deltaY * 0.001)));
  };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    // Add passive: false to enable preventDefault in wheel events
    canvas.addEventListener('wheel', handleWheel, { passive: false });
    return () => {
      canvas.removeEventListener('wheel', handleWheel);
    };
  }, []);

  // Main 3D Canvas Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animationId;
    
    // Auto-rotation handling inside loop
    let currentYaw = yaw;
    let currentPitch = pitch;

    const render = () => {
      // Resize to container size dynamically
      const width = canvas.width = containerRef.current.clientWidth;
      const height = canvas.height = 420;

      // Increment rotation angles
      if (autoRotate && !dragRef.current.isDragging) {
        currentYaw += 0.003;
      } else {
        currentYaw = yaw;
      }
      currentPitch = pitch;

      // Clear with dynamic radial grid background
      ctx.fillStyle = '#0B0F19';
      ctx.fillRect(0, 0, width, height);

      // Starfield / background dust matrix
      ctx.fillStyle = 'rgba(99, 102, 241, 0.15)';
      for (let i = 0; i < 40; i++) {
        const starX = (Math.sin(i * 987) * 0.5 + 0.5) * width;
        const starY = (Math.cos(i * 321) * 0.5 + 0.5) * height;
        ctx.fillRect(starX, starY, 1.5, 1.5);
      }

      timeRef.current += 1;
      const t = timeRef.current;

      // Focal calculations
      const fov = 380;
      const cameraDistance = 280 + (1 - zoom) * 150;

      // Rotation matrix values
      const cosY = Math.cos(currentYaw);
      const sinY = Math.sin(currentYaw);
      const cosP = Math.cos(currentPitch);
      const sinP = Math.sin(currentPitch);

      // Helper to project 3D points to 2D
      const project = (x, y, z) => {
        // Rotate around Y axis (Yaw)
        const rx = x * cosY - z * sinY;
        const rz = x * sinY + z * cosY;

        // Rotate around X axis (Pitch)
        const ry = y * cosP - rz * sinP;
        const rDepth = y * sinP + rz * cosP;

        const totalDepth = rDepth + cameraDistance;
        if (totalDepth <= 30) return null;

        const scale = (fov / totalDepth) * zoom;
        const screenX = width / 2 + rx * scale;
        const screenY = height / 2 + ry * scale;

        return { x: screenX, y: screenY, depth: totalDepth, scale };
      };

      // 1. Draw 3D Grid Floor
      if (showGrid) {
        const gridY = 80; // Grid plane height
        const gridSize = 160;
        const gridStep = 40;

        ctx.strokeStyle = 'rgba(51, 65, 85, 0.15)';
        ctx.lineWidth = 1;

        // Draw horizontal & longitudinal grid lines
        for (let val = -gridSize; val <= gridSize; val += gridStep) {
          // Line along Z
          const p1 = project(-gridSize, gridY, val);
          const p2 = project(gridSize, gridY, val);
          if (p1 && p2) {
            ctx.beginPath();
            ctx.moveTo(p1.x, p1.y);
            ctx.lineTo(p2.x, p2.y);
            ctx.stroke();
          }

          // Line along X
          const p3 = project(val, gridY, -gridSize);
          const p4 = project(val, gridY, gridSize);
          if (p3 && p4) {
            ctx.beginPath();
            ctx.moveTo(p3.x, p3.y);
            ctx.lineTo(p4.x, p4.y);
            ctx.stroke();
          }
        }

        // Perspective concentric grid glow circle in vector space center
        ctx.beginPath();
        for (let angle = 0; angle <= Math.PI * 2; angle += 0.1) {
          const rCenter = 100;
          const gx = rCenter * Math.cos(angle);
          const gz = rCenter * Math.sin(angle);
          const gp = project(gx, gridY, gz);
          if (gp) {
            if (angle === 0) ctx.moveTo(gp.x, gp.y);
            else ctx.lineTo(gp.x, gp.y);
          }
        }
        ctx.strokeStyle = 'rgba(99, 102, 241, 0.08)';
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }

      // 2. Draw Vector Origin Space Axes
      if (showGrid) {
        const axes = [
          { dx: 180, dy: 0, dz: 0, color: 'rgba(239, 68, 68, 0.3)', label: 'Semantic Dim X' }, // Red (X)
          { dx: 0, dy: -120, dz: 0, color: 'rgba(34, 197, 94, 0.3)', label: 'Clustering Y' }, // Green (Y)
          { dx: 0, dy: 0, dz: 180, color: 'rgba(59, 130, 246, 0.3)', label: 'Vector Proximity Z' } // Blue (Z)
        ];

        axes.forEach(axis => {
          const o = project(0, 0, 0);
          const target = project(axis.dx, axis.dy, axis.dz);

          if (o && target) {
            ctx.beginPath();
            ctx.moveTo(o.x, o.y);
            ctx.lineTo(target.x, target.y);
            ctx.strokeStyle = axis.color;
            ctx.lineWidth = 1.5;
            ctx.stroke();

            // Labeled axes heads
            ctx.fillStyle = axis.color;
            ctx.font = '8px monospace';
            ctx.fillText(axis.label, target.x + 4, target.y - 4);
          }
        });
      }

      // 3. Project and Sort Clusters by Depth (for painters algorithm depth correct rendering)
      const projectedNodes = [];

      mappedClusters.forEach((cluster) => {
        // Floating organic animation shift
        const phase = cluster.id * 1.5;
        const ax = cluster.baseX + Math.sin(t * 0.009 + phase) * 12;
        const ay = cluster.baseY + Math.cos(t * 0.012 + phase) * 8;
        const az = cluster.baseZ + Math.sin(t * 0.007 + phase) * 12;

        const mainProj = project(ax, ay, az);
        if (!mainProj) return;

        // Visual radius based on ticket count, styled to look premium
        const nodeRadius = Math.max(8, Math.min(22, 6 + cluster.ticketCount * 1.5));

        // Individual ticket particles orbiting the cluster
        const projectedOrbits = [];
        cluster.orbits.forEach((orb) => {
          // Orbit phase calculations
          const angle = t * orb.speed + orb.angleOffset;
          // Local circle coordinates
          let lox = orb.radius * Math.cos(angle);
          let loy = orb.radius * Math.sin(angle) * orb.tiltX;
          let loz = orb.radius * Math.sin(angle) * (1 - Math.abs(orb.tiltZ));

          // Combine with cluster coordinates
          const op = project(ax + lox, ay + loy, az + loz);
          if (op) {
            projectedOrbits.push({
              x: op.x,
              y: op.y,
              depth: op.depth,
              scale: op.scale
            });
          }
        });

        projectedNodes.push({
          cluster,
          x: mainProj.x,
          y: mainProj.y,
          depth: mainProj.depth,
          scale: mainProj.scale,
          radius: nodeRadius,
          orbits: projectedOrbits,
          ax, ay, az // Animated coordinates
        });
      });

      // Sort nodes back-to-front
      projectedNodes.sort((a, b) => b.depth - a.depth);

      // Save screen coordinates for mouse hover tests
      screenPositionsRef.current = projectedNodes.map((pn) => ({
        x: pn.x,
        y: pn.y,
        cluster: pn.cluster
      }));

      // Render each node and its respective elements
      projectedNodes.forEach((node) => {
        const { cluster, x, y, radius, scale, depth, orbits, ax, ay, az } = node;
        const isHovered = hoveredCluster && hoveredCluster.id === cluster.id;

        // A. Draw Vector Lines connecting cluster back to center
        if (showVectors) {
          const originProj = project(0, 0, 0);
          if (originProj) {
            ctx.beginPath();
            ctx.moveTo(originProj.x, originProj.y);
            ctx.lineTo(x, y);
            
            // Vibrant gradient fading to origin
            const vectorGrad = ctx.createLinearGradient(originProj.x, originProj.y, x, y);
            vectorGrad.addColorStop(0, 'rgba(99, 102, 241, 0.05)');
            vectorGrad.addColorStop(1, isHovered ? 'rgba(99, 102, 241, 0.4)' : 'rgba(99, 102, 241, 0.15)');
            
            ctx.strokeStyle = vectorGrad;
            ctx.lineWidth = isHovered ? 2 : 1;
            ctx.stroke();
          }
        }

        // B. Render orbiting ticket particles
        orbits.forEach((p) => {
          ctx.beginPath();
          ctx.arc(p.x, p.y, Math.max(1, 1.8 * p.scale), 0, Math.PI * 2);
          // Faded particles based on depth
          ctx.fillStyle = cluster.color + 'a0'; 
          ctx.fill();

          // Delicate trail lines back to cluster center
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(x, y);
          ctx.strokeStyle = cluster.color + '0f'; // very light connection
          ctx.lineWidth = 0.5;
          ctx.stroke();
        });

        // C. Render Node Glow halo
        const glowRad = radius * (1.6 + Math.abs(Math.sin(t * 0.02)) * 0.25);
        const grad = ctx.createRadialGradient(x, y, radius * 0.4, x, y, glowRad);
        
        grad.addColorStop(0, cluster.color);
        grad.addColorStop(0.3, cluster.color + '40');
        grad.addColorStop(1, 'rgba(0,0,0,0)');

        ctx.beginPath();
        ctx.arc(x, y, glowRad, 0, Math.PI * 2);
        ctx.fillStyle = grad;
        ctx.fill();

        // D. Draw Core Solid Sphere
        ctx.beginPath();
        ctx.arc(x, y, radius, 0, Math.PI * 2);
        ctx.fillStyle = isHovered ? '#FFFFFF' : cluster.color;
        ctx.fill();

        // White border ring on hover or escalating state
        ctx.strokeStyle = cluster.status === "Escalated_to_Engineering" ? 'rgba(255, 255, 255, 0.8)' : 'rgba(255,255,255,0.3)';
        ctx.lineWidth = isHovered ? 2.5 : 1;
        ctx.stroke();

        // E. Add ID text overlay inside or near cluster
        ctx.fillStyle = '#FFFFFF';
        ctx.font = 'bold 9px monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(`#${cluster.id}`, x, y + radius + 10);
      });

      animationId = requestAnimationFrame(render);
    };

    render();

    return () => {
      cancelAnimationFrame(animationId);
    };
  }, [mappedClusters, yaw, pitch, zoom, autoRotate, showGrid, showVectors, hoveredCluster]);

  return (
    <div ref={containerRef} className="relative w-full bg-[#131B2F] border border-slate-800/80 rounded-2xl p-6 shadow-xl select-none group">
      
      {/* Visual Header */}
      <div className="flex justify-between items-center mb-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center gap-2">
            <Compass className="text-indigo-400 animate-spin-slow" size={22} /> Interactive 3D Vector Space
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">Real-time FAISS multi-dimensional cluster topology. Drag to orbit, scroll to zoom.</p>
        </div>

        {/* Toolbar Settings Panel */}
        <div className="flex gap-2">
          <button
            onClick={() => setAutoRotate(!autoRotate)}
            className={`p-2 rounded-lg border text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
              autoRotate 
                ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400' 
                : 'bg-slate-800/50 border-slate-700/60 text-slate-400 hover:text-slate-300'
            }`}
            title="Toggle Space Auto-Rotation"
          >
            {autoRotate ? <RotateCw size={14} className="animate-spin-slow"/> : <RotateCcw size={14}/>}
            <span>{autoRotate ? "Auto-Rotate" : "Paused"}</span>
          </button>

          <button
            onClick={() => setShowGrid(!showGrid)}
            className={`p-2 rounded-lg border text-xs transition-all cursor-pointer ${
              showGrid 
                ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400' 
                : 'bg-slate-800/50 border-slate-700/60 text-slate-400 hover:text-slate-300'
            }`}
            title="Toggle Perspective Grid Floor"
          >
            <Grid size={14}/>
          </button>

          <button
            onClick={() => setShowVectors(!showVectors)}
            className={`p-2 rounded-lg border text-xs transition-all cursor-pointer ${
              showVectors 
                ? 'bg-indigo-500/10 border-indigo-500/30 text-indigo-400' 
                : 'bg-slate-800/50 border-slate-700/60 text-slate-400 hover:text-slate-300'
            }`}
            title="Toggle Origin Vector Lines"
          >
            <Link size={14}/>
          </button>
        </div>
      </div>

      {/* Main interactive 3D canvas viewport */}
      <div className="relative border border-slate-800/80 rounded-xl overflow-hidden bg-[#0A0F1C] cursor-grab active:cursor-grabbing">
        <canvas
          ref={canvasRef}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUpOrLeave}
          onMouseLeave={handleMouseUpOrLeave}
          className="block w-full h-[420px]"
        />

        {/* Legend block overlay inside Canvas */}
        <div className="absolute bottom-4 left-4 bg-slate-900/80 backdrop-blur-md border border-slate-800 px-3 py-2 rounded-lg text-[10px] space-y-1.5 pointer-events-none">
          <div className="font-bold text-slate-400 uppercase tracking-wider mb-0.5">Topological Index</div>
          <div className="flex items-center gap-1.5 text-slate-300">
            <span className="w-2.5 h-2.5 rounded-full bg-[#f59e0b]"></span> Open Spikes
          </div>
          <div className="flex items-center gap-1.5 text-slate-300">
            <span className="w-2.5 h-2.5 rounded-full bg-[#f43f5e] animate-pulse"></span> Escalated Pipeline
          </div>
          <div className="flex items-center gap-1.5 text-slate-300">
            <span className="w-1.5 h-1.5 rounded-full bg-slate-500"></span> Orbiting Ticket Vectors
          </div>
        </div>

        {/* Depth Fog overlays at boundaries to emphasize 3D */}
        <div className="absolute inset-x-0 top-0 h-10 bg-gradient-to-b from-[#0A0F1C] to-transparent pointer-events-none"></div>
        <div className="absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-[#0A0F1C] to-transparent pointer-events-none"></div>

        {/* Dynamic Glassmorphic Interactive Hover Tooltip */}
        {hoveredCluster && (
          <div
            className="absolute z-30 pointer-events-none transition-all duration-75 ease-out"
            style={{
              left: `${tooltipPos.x}px`,
              top: `${tooltipPos.y}px`,
              transform: 'translate(-50%, -100%)'
            }}
          >
            <div className="bg-[#101726]/90 backdrop-blur-xl border border-slate-700/80 shadow-[0_10px_30px_rgba(0,0,0,0.6)] px-4 py-3 rounded-xl min-w-[240px] text-xs space-y-2 relative">
              
              {/* Tooltip Header */}
              <div className="flex justify-between items-center">
                <span className="bg-slate-800 border border-slate-700 text-slate-300 px-2 py-0.5 rounded font-mono text-[10px]">
                  Cluster #{hoveredCluster.id}
                </span>
                <span className={`font-bold uppercase tracking-wider text-[9px] px-2 py-0.5 rounded ${
                  hoveredCluster.status === "Escalated_to_Engineering" 
                    ? "bg-rose-500/10 text-rose-400 border border-rose-500/20" 
                    : "bg-amber-500/10 text-amber-400 border border-amber-500/20"
                }`}>
                  {hoveredCluster.status === "Escalated_to_Engineering" ? "Escalated" : "Open"}
                </span>
              </div>

              {/* Title */}
              <h4 className="font-bold text-white text-sm line-clamp-1 leading-tight">{hoveredCluster.name}</h4>

              {/* Volume details */}
              <div className="flex justify-between items-center text-[10px] text-slate-400 pt-1 border-t border-slate-800">
                <span>Vector Dimension:</span>
                <span className="text-white font-bold">{hoveredCluster.ticketCount} tickets clustered</span>
              </div>

              {/* Quick AI Summary Snippet */}
              <div className="text-[10px] text-slate-400 italic bg-slate-900/60 p-2 rounded-lg border border-slate-800/80 leading-relaxed font-mono">
                {hoveredCluster.llmReport && hoveredCluster.llmReport !== "Pending analysis..." 
                  ? hoveredCluster.llmReport.substring(0, 75) + "..." 
                  : "Continuous deduplication scanning active."}
              </div>

              {/* Little down caret arrow */}
              <div className="absolute bottom-0 left-1/2 -translate-x-1/2 translate-y-full w-0 h-0 border-l-[6px] border-l-transparent border-r-[6px] border-r-transparent border-t-[6px] border-t-[#101726]/90"></div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
