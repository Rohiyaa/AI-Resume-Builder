import React from "react";

export interface StructuredResume {
  header: {
    full_name: string;
    headline: string;
    email: string;
    phone: string;
    location: string;
    linkedin_url: string;
    github_url: string;
    portfolio_url: string;
  };
  summary: string;
  skills: Record<string, string[]>;
  experience: Array<{
    company: string;
    job_title: string;
    start_date: string;
    end_date: string;
    bullets: string[];
    technologies: string[];
  }>;
  projects: Array<{
    name: string;
    description: string;
    technologies: string[];
    project_url?: string;
    repository_url?: string;
    bullets: string[];
  }>;
  education: Array<{
    institution: string;
    degree: string;
    specialization: string;
    start_date: string;
    end_date: string;
    grade: string;
  }>;
  certifications: Array<{ name: string; issuer: string; date: string }>;
  achievements: string[];
}

interface Props {
  data: StructuredResume;
  templateKey: string;
}

export const TemplateRenderer: React.FC<Props> = ({ data, templateKey }) => {
  const stylesByTemplate: Record<string, { wrapper: string; header: string; sectionTitle: string }> = {
    minimal_ats: {
      wrapper: "font-sans text-black text-sm leading-relaxed p-8 bg-white",
      header: "text-center border-b border-black pb-3 mb-4",
      sectionTitle: "font-bold uppercase tracking-wider text-xs border-b border-black pb-1 mb-2 mt-4"
    },
    modern: {
      wrapper: "font-sans text-slate-800 text-sm leading-relaxed p-8 bg-white",
      header: "border-l-4 border-blue-700 pl-4 mb-5",
      sectionTitle: "font-semibold uppercase tracking-wide text-blue-800 text-xs border-b border-blue-200 pb-1 mb-2 mt-4"
    },
    technical: {
      wrapper: "font-mono text-slate-900 text-xs leading-snug p-7 bg-white",
      header: "flex justify-between items-baseline border-b-2 border-slate-800 pb-3 mb-4",
      sectionTitle: "font-bold uppercase bg-slate-100 px-2 py-1 text-slate-900 mb-2 mt-3"
    },
    compact: {
      wrapper: "font-sans text-slate-900 text-[11px] leading-tight p-5 bg-white",
      header: "border-b border-slate-400 pb-2 mb-2",
      sectionTitle: "font-bold uppercase text-[10px] text-emerald-900 border-b border-emerald-300 mb-1 mt-2"
    },
    graduate: {
      wrapper: "font-sans text-slate-800 text-sm p-8 bg-white",
      header: "text-center bg-slate-50 p-4 rounded mb-4",
      sectionTitle: "font-bold text-indigo-700 uppercase text-xs border-b border-indigo-200 pb-1 mb-2 mt-4"
    },
    experienced: {
      wrapper: "font-serif text-slate-900 text-sm p-8 bg-white",
      header: "border-b-2 border-amber-800 pb-3 mb-5",
      sectionTitle: "font-bold uppercase tracking-widest text-amber-900 text-xs mb-2 mt-4"
    },
    executive: {
      wrapper: "font-serif text-neutral-900 text-sm leading-relaxed p-10 bg-white",
      header: "text-center border-b-2 border-neutral-900 pb-4 mb-6",
      sectionTitle: "font-bold uppercase tracking-[0.15em] text-neutral-800 text-xs border-b border-neutral-300 pb-1 mb-3 mt-5"
    }
  };

  const st = stylesByTemplate[templateKey] || stylesByTemplate.technical;
  const h = data?.header || {
    full_name: "", headline: "", email: "", phone: "", location: "",
    linkedin_url: "", github_url: "", portfolio_url: ""
  };

  return (
    <div className={`shadow-lg rounded border border-slate-200 min-h-[842px] ${st.wrapper}`}>
      <div className={st.header}>
        <div>
          <h1 className="text-2xl font-bold">{h.full_name}</h1>
          {h.headline && <p className="text-slate-600 font-medium">{h.headline}</p>}
        </div>
        <div className="text-xs text-slate-600 mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
          {h.email && (
            <a
              href={`mailto:${h.email.replace(/^mailto:/, "")}`}
              className="text-blue-600 dark:text-blue-500 hover:underline inline-flex items-center gap-0.5"
            >
              <span>✉</span> {h.email.replace(/^mailto:/, "")}
            </a>
          )}
          {h.phone && <span>{h.phone}</span>}
          {h.location && <span>{h.location}</span>}
          {h.portfolio_url && (
            <>
              <span className="text-slate-400">•</span>
              <a
                href={h.portfolio_url.startsWith("http") ? h.portfolio_url : `https://${h.portfolio_url}`}
                target="_blank"
                rel="noreferrer"
                className="text-blue-600 dark:text-blue-500 hover:underline font-medium inline-flex items-center gap-0.5"
              >
                <span>🌐</span> Portfolio
              </a>
            </>
          )}
          {h.linkedin_url && (
            <>
              <span className="text-slate-400">•</span>
              <a
                href={h.linkedin_url.startsWith("http") ? h.linkedin_url : `https://${h.linkedin_url}`}
                target="_blank"
                rel="noreferrer"
                className="text-blue-600 dark:text-blue-500 hover:underline font-medium"
              >
                LinkedIn
              </a>
            </>
          )}
          {h.github_url && (
            <>
              <span className="text-slate-400">•</span>
              <a
                href={h.github_url.startsWith("http") ? h.github_url : `https://${h.github_url}`}
                target="_blank"
                rel="noreferrer"
                className="text-blue-600 dark:text-blue-500 hover:underline font-medium"
              >
                GitHub
              </a>
            </>
          )}
        </div>
      </div>

      {data?.summary && (
        <section>
          <h2 className={st.sectionTitle}>Professional Summary</h2>
          <p>{data.summary}</p>
        </section>
      )}

      {Object.keys(data?.skills || {}).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Technical Skills</h2>
          <div className="space-y-1">
            {Object.entries(data.skills || {}).map(([cat, items]) => (
              <div key={cat}>
                <span className="font-semibold">{cat}: </span>
                <span>{Array.isArray(items) ? items.join(", ") : String(items)}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {(data?.experience || []).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Professional Experience</h2>
          <div className="space-y-3">
            {(data.experience || []).map((exp, idx) => (
              <div key={idx}>
                <div className="flex justify-between font-semibold">
                  <span>{exp.job_title} — {exp.company}</span>
                  <span className="text-xs text-slate-500">{exp.start_date} – {exp.end_date}</span>
                </div>
                <ul className="list-disc list-inside space-y-0.5 mt-1">
                  {(exp.bullets || []).map((b, bi) => (
                    <li key={bi}>{typeof b === "string" ? b : JSON.stringify(b)}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}

      {(data?.projects || []).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Projects</h2>
          <div className="space-y-3">
            {(data.projects || []).map((proj, idx) => (
              <div key={idx}>
                <div className="flex justify-between items-baseline font-semibold flex-wrap gap-1">
                  <div className="flex items-center flex-wrap gap-2">
                    <span>{proj.name}</span>
                    {proj.repository_url && (
                      <a
                        href={proj.repository_url.startsWith("http") ? proj.repository_url : `https://${proj.repository_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[11px] font-normal px-1.5 py-0.2 rounded bg-slate-100 hover:bg-slate-200 text-blue-700 dark:text-blue-400 border border-slate-300 dark:border-slate-700 underline"
                      >
                        GitHub ↗
                      </a>
                    )}
                    {proj.project_url && (
                      <a
                        href={proj.project_url.startsWith("http") ? proj.project_url : `https://${proj.project_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[11px] font-normal px-1.5 py-0.2 rounded bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-300 underline"
                      >
                        Live Project ↗
                      </a>
                    )}
                  </div>
                  {proj.technologies?.length > 0 && (
                    <span className="text-xs italic text-slate-600 font-normal">{proj.technologies.join(", ")}</span>
                  )}
                </div>
                {proj.description && proj.description.toLowerCase() !== proj.name.toLowerCase() && (
                  <p className="text-xs text-slate-700 mt-0.5">{proj.description}</p>
                )}
                <ul className="list-disc list-inside space-y-0.5 mt-1">
                  {(proj.bullets || []).map((b, bi) => (
                    <li key={bi}>{typeof b === "string" ? b : JSON.stringify(b)}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>
      )}

      {(data?.education || []).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Education</h2>
          <div className="space-y-2">
            {(data.education || []).map((edu, idx) => (
              <div key={idx} className="flex justify-between">
                <div>
                  <span className="font-semibold">{edu.degree} {edu.specialization}</span> — {edu.institution}
                </div>
                <div className="text-xs text-slate-600">
                  {edu.start_date} – {edu.end_date} {edu.grade ? `| ${edu.grade}` : ""}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {(data?.certifications || []).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Certifications</h2>
          <div className="space-y-1.5">
            {(data.certifications || []).map((cert, idx) => (
              <div key={idx} className="flex justify-between items-baseline text-xs">
                <div>
                  <span className="font-semibold">{cert.name}</span>
                  {cert.issuer && <span className="text-slate-600 dark:text-slate-400"> — {cert.issuer}</span>}
                </div>
                {cert.date && <span className="text-xs text-slate-500">{cert.date}</span>}
              </div>
            ))}
          </div>
        </section>
      )}

      {(data?.achievements || []).length > 0 && (
        <section>
          <h2 className={st.sectionTitle}>Achievements</h2>
          <ul className="list-disc list-inside space-y-0.5 mt-1 text-xs">
            {(data.achievements || []).map((ach, idx) => (
              <li key={idx}>{typeof ach === "string" ? ach : ((ach as any)?.title || JSON.stringify(ach))}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};
