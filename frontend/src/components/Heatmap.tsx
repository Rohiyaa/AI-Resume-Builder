import React from "react";

export interface HeatmapCell {
  date: string;
  generations: number;
  applications: number;
  active_count: number;
}

interface HeatmapProps {
  cells: HeatmapCell[];
  mode: "applications" | "generations";
  currentStreak: number;
  longestStreak: number;
  totalActiveDays: number;
  onModeChange: (m: "applications" | "generations") => void;
}

export const ActivityHeatmap: React.FC<HeatmapProps> = ({
  cells, mode, currentStreak, longestStreak, totalActiveDays, onModeChange
}) => {
  const getColorClass = (count: number) => {
    if (count === 0) return "bg-slate-100 dark:bg-slate-800";
    if (count === 1) return "bg-emerald-200 dark:bg-emerald-900";
    if (count === 2) return "bg-emerald-400 dark:bg-emerald-700";
    if (count === 3) return "bg-emerald-600 dark:bg-emerald-500";
    return "bg-emerald-800 dark:bg-emerald-400";
  };

  return (
    <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 shadow-sm">
      <div className="flex flex-wrap justify-between items-center gap-4 mb-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">
            365-Day Contribution & Application Streak
          </h3>
          <p className="text-xs text-slate-500">
            Current Streak: <strong>{currentStreak} days</strong> | Longest Streak: <strong>{longestStreak} days</strong> | Active Days: <strong>{totalActiveDays}</strong>
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <button
            onClick={() => onModeChange("applications")}
            className={`px-3 py-1.5 rounded-md font-medium ${
              mode === "applications"
                ? "bg-emerald-600 text-white"
                : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            Actual Applications
          </button>
          <button
            onClick={() => onModeChange("generations")}
            className={`px-3 py-1.5 rounded-md font-medium ${
              mode === "generations"
                ? "bg-blue-600 text-white"
                : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            }`}
          >
            Resume Generations
          </button>
        </div>
      </div>

      <div className="grid grid-flow-col grid-rows-7 gap-1 overflow-x-auto pb-2">
        {cells.map((cell) => (
          <div
            key={cell.date}
            title={`${cell.date} | Applications: ${cell.applications} | Resumes Generated: ${cell.generations}`}
            className={`w-3 h-3 rounded-sm ${getColorClass(cell.active_count)}`}
          />
        ))}
      </div>
    </div>
  );
};