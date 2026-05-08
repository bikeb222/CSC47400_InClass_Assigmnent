# Education for All Donor Dashboard

Dash and Plotly dashboard for exploring donor frequency patterns and relationships with car, university, favourite colour, and movie genre.

This deployment uses only `app_relationships.py`.

## Local run

```bash
pip install -r requirements.txt
python app_relationships.py
```

Open `http://127.0.0.1:8051`.

## Render deployment

This repo includes `render.yaml` and `Procfile`.

Render start command:

```bash
gunicorn app_relationships:server
```
