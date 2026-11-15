ai-resume-tracker/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── exceptions.py
│   │   ├── database/
│   │   │   └── connection.py
│   │   ├── models/
│   │   │   └── entities.py
│   │   ├── schemas/
│   │   │   └── payloads.py
│   │   ├── services/
│   │   │   ├── ollama_service.py
│   │   │   ├── parser_service.py
│   │   │   ├── eligibility_engine.py
│   │   │   ├── export_service.py
│   │   │   ├── analytics_service.py
│   │   │   └── github_service.py
│   │   └── api/
│   │       └── routes.py
│   ├── tests/
│   │   └── test_suite.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── types/
│   │   │   └── index.ts
│   │   ├── services/
│   │   │   └── api.ts
│   │   ├── components/
│   │   │   ├── TemplateRenderer.tsx
│   │   │   └── Heatmap.tsx
│   │   └── App.tsx
│   ├── package.json
│   └── vite.config.ts
└── start_windows.bat