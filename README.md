# FOX Home Apps

Experimental Home Assistant OS app repository. No FOX dashboard runtime,
home graphics, household configuration, or credentials are distributed here.

## Install

1. In Home Assistant, open Settings → Apps (Add-ons) → App store.
2. In the store menu, choose Repositories and add:
   `https://github.com/3dfux/fox-home-apps`.
3. Install FOX Update Manager (experimental), start it, and open the Web UI.
4. Follow the installer: stage a trusted development runtime ZIP using its
   separately provided SHA-256, explicitly activate it, and import a trusted
   house-scene ZIP using its supplied SHA-256.
5. Register the development loader once in Dashboard Resources as a JavaScript
   module: `/local/fox-core/fox-loader-development.js`. Create a new manual
   card and use the starter displayed in the installer.

No GitHub token is needed for local ZIP upload. This is a pilot; on a fresh
Home Assistant OS installation, confirm the app build, startup, Ingress,
runtime, graphics and dashboard. Keep an existing dashboard unchanged.
For details and limitations see [app documentation](fox_updater/README.md).

## Future updates

App version 0.3.0 adds explicit catalog-based development updates. Configure a trusted private distribution repository and an expiring Contents: Read credential restricted to that repository in app options, then restart. Check for updates, download and verify a release, and explicitly activate it. Local verified versions remain available for rollback. Offline ZIPs remain supported. No house configuration or assets are updated by this operation.

## Online house graphics (0.4.0)
Configure a separate private house repository and its scoped read-only token
in app options. Check the private house catalog, select a house version and
download/install the graphics directly on Home Assistant. No ZIP transfer
from the phone is required. The installer displays the starter card YAML;
existing assets and dashboard configuration stay untouched.

## Energy Manager (experimental)
Install FOX Energy Manager separately for observation-only energy planning.
It is disabled by default; no device commands are available. See its [documentation](fox_energy_manager/DOCS.md).

## Migration from the earlier repository
This SHA-1 Git repository replaces the experimental SHA-256 app repository for compatibility. The apps retain their versions; their SHA-256 package checks are unchanged. During migration, leave the old updater stopped and keep its private repository settings. Install the new updater, re-enter those settings locally, and confirm its local status and catalog before uninstalling the old app and removing the old repository. Do not run both updaters or activate a release during migration. Existing dashboard resources and installed graphics need no migration.
