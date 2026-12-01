
<p align="center">
  <a href="https://github.com/biswakosh/Workshop-IT">
    <img src="https://raw.githubusercontent.com/biswakosh/workshop-app/f2b7220905d75eed73246fb853ef7ae44e687c51/1d488a7c-fa71-4752-bbe2-85be55827453.webp" alt="Workshop CMS" width="100%">
  </a>
</p>

<h1 align="center">Workshop CMS</h1>

<p align="center">
  <strong>Open-Source CMS for Websites, Apps, and Software Development</strong>
</p>

<p align="center">
  A Python-powered content management system with a modular architecture and compatibility features inspired by WordPress workflows.
</p>

<p align="center">
  <a href="https://github.com/biswakosh/Workshop-IT">GitHub Repository</a> ·
  <a href="https://github.com/biswakosh/Workshop-IT/issues">Report an Issue</a>
</p>

---

## About Workshop CMS

**Workshop CMS** is an open-source project focused on making content management and web development more accessible through a Python-based architecture.

The project aims to provide a flexible foundation for managing website content, extending functionality, and exploring compatibility with familiar WordPress themes, plugins, and publishing workflows.

Workshop CMS is also intended to grow toward broader development workflows for web applications, desktop software, mobile applications, and AI-powered integrations as those capabilities are implemented.

## Key Features

- **Python-based architecture** — a modular project structure for development and maintenance.
- **Content management** — tools for managing posts, pages, and other supported content.
- **Theme management** — a ZIP-based theme installation workflow for supported themes.
- **WordPress compatibility layer** — support for selected WordPress theme formats and plugin conventions.
- **Plugin architecture** — a foundation for extending the CMS with supported plugins.
- **REST API** — API endpoints for supported content operations.
- **Content migration** — WXR XML import/export workflows, where implemented.
- **Administration dashboard** — a dedicated interface for supported site-management tasks.
- **Extensible roadmap** — opportunities for future integrations and additional development tools.

> **Compatibility notice:** Not every WordPress theme or plugin is guaranteed to work. Compatibility depends on the implementation, PHP requirements, external dependencies, and the features used by each package.

## Technology

The project is Python-powered and uses a modular application structure. The exact dependencies and setup requirements should be checked against the current repository.

- Python
- SQLite data storage, where configured
- HTML, CSS, and JavaScript for web interfaces
- REST API architecture
- WordPress-inspired compatibility modules

## Project Structure

The following is an illustrative overview of the project structure. Actual files may differ between versions.

```text
Workshop-IT/
├── manage.py
├── workshop/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── ws_includes/
├── ws_compat/
├── ws_admin/
└── ws-content/
    └── plugins/
```

## Getting Started

### 1. Requirements

Before running the project, check its current requirements and install the appropriate Python version and dependencies.

- Python
- Git
- pip

### 2. Clone the Repository

```bash
git clone https://github.com/biswakosh/Workshop-IT.git
```

### 3. Open the Project Directory

```bash
cd Workshop-IT
```

### 4. Install Dependencies

If the repository contains a `requirements.txt` file, run:

```bash
python -m pip install -r requirements.txt
```

If no requirements file exists, follow the installation instructions provided in the repository.

### 5. Run the Application

If the project supports the following development-server command, run:

```bash
python manage.py runserver 127.0.0.1:3000
```

Then open:

- Website: `http://127.0.0.1:3000/`
- Admin dashboard: `http://127.0.0.1:3000/ws-admin/`

These commands and routes depend on the current implementation. If they do not work, check the project's entry point and URL configuration.

## WordPress Compatibility

Workshop CMS is designed to explore compatibility with selected WordPress formats and conventions.

Areas of interest include:

- Block-theme files and `theme.json`
- Classic theme template conventions
- Supported plugin hooks and shortcodes
- Theme ZIP installation
- WXR XML content migration
- WordPress-style REST API routes

Compatibility is implementation-dependent. Test each theme or plugin before using it on a production website.

## API

The project describes the following API route patterns for supported implementations:

```text
/ws-json/ws/v2/
/wp-json/wp/v2/
```

Check the current source code for available endpoints, authentication requirements, and supported operations.

## Roadmap

Potential areas for continued development include:

- Improving the CMS core and administration interface
- Expanding theme and plugin compatibility
- Enhancing the REST API and documentation
- Improving security, testing, and deployment workflows
- Exploring AI-assisted development features
- Exploring web, desktop, and mobile application workflows

Roadmap items should not be considered implemented features unless they are available in the current codebase.

## Contributing

Contributions, bug reports, ideas, and documentation improvements are welcome.

1. Fork the repository.
2. Create a branch for your changes.
3. Make and test your changes.
4. Submit a pull request with a clear description.

For bugs or feature requests, visit:

https://github.com/biswakosh/Workshop-IT/issues

## Security

Please do not publish passwords, API keys, secret tokens, or other credentials in source code or issue reports.

Before deploying a development build publicly, review authentication, default credentials, file uploads, permissions, database configuration, and production security settings.

If you discover a security issue, report it responsibly through an appropriate private channel.

## License

Please check the repository for its current `LICENSE` file and licensing terms before redistributing or using the project commercially.

## Project Links

- **Repository:** https://github.com/biswakosh/Workshop-IT
- **Issues:** https://github.com/biswakosh/Workshop-IT/issues

---

<p align="center">
  <strong>Workshop CMS</strong><br>
  Building an open-source foundation for flexible digital projects.
</p>
