# Copyright 2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_14 )

inherit git-r3 python-any-r1 systemd

DESCRIPTION="Template-driven many-to-many message router delivering events to Telegram"
HOMEPAGE="https://github.com/Sheridan/observer"
EGIT_REPO_URI="https://github.com/Sheridan/observer.git"

LICENSE="GPL-3"
SLOT="0"
KEYWORDS=""
# Live-ebuild declaration: portage grants the unpack phase network access
# only to ebuilds marked live, which the git-r3 fetch needs under
# FEATURES="network-sandbox".
PROPERTIES="live"
IUSE="systemd test"
RESTRICT="!test? ( test )"

# The journal bindings serve the journald input, so they follow the systemd
# USE flag and are pulled in only when it is enabled.
# urllib3 is imported directly by the transport code, not only transitively
# through requests.
RDEPEND="
	dev-lang/python:3.14=
	dev-python/jinja2
	dev-python/bottle
	dev-python/requests
	dev-python/urllib3
	dev-python/pyyaml
	systemd? ( dev-python/python-systemd )
	acct-user/observer
"
# acct-user.eclass: BDEPEND because src_install's fowners must resolve the
# service user at build time. The test framework powers the unit-test layer
# of src_test, so it is pulled in only when the test USE flag is enabled.
BDEPEND="
	acct-user/observer
	test? ( dev-python/pytest )
"

# Observer is pure Python: there is nothing to compile, and the repository
# Makefile is a developer convenience whose default target starts the
# service — the merge must not run it. The explicit no-op keeps portage's
# default_src_compile from invoking emake on that Makefile.
src_compile() { :; }

src_test() {
	local -x PYTHONPATH="${S}/src"
	pytest tests/unit
}

src_install() {
	# The project has no build system: the package is copied into the
	# interpreter's site directory and reached through a wrapper.
	local sitedir
	sitedir=$(python_get_sitedir)
	insinto "${sitedir}"
	doins -r src/observer

	# Launcher mirroring `python -m observer` under the selected interpreter.
	# The `-P` (safe path) shebang flag keeps the script directory
	# (/usr/bin) out of sys.path, so python-exec2 wrapper scripts carried
	# there by other packages (bottle.py from dev-python/bottle) cannot
	# shadow the site-packages imports.
	cat > "${T}/observer" <<-EOF
		#!/usr/bin/${EPYTHON} -P
		import runpy
		runpy.run_module('observer', run_name='__main__', alter_sys=True)
	EOF
	dobin "${T}/observer"

	# Documentation travels as package documentation: the README, the
	# doc/ reference set, and the bundled examples.
	dodoc README.md
	dodoc -r doc examples

	# System configuration and templates under /etc, which is
	# CONFIG_PROTECTED: administrator edits survive upgrades. The config is
	# group-readable only because it will hold the real bot token.
	insinto /etc/observer
	doins -r "${FILESDIR}/templates"
	insopts -m0640 -gobserver
	doins "${FILESDIR}/config.yaml"

	use systemd && systemd_dounit "${FILESDIR}/observer.service"

	# State directory the service writes session storage into, kept across
	# upgrades and owned by the service user.
	keepdir /var/lib/observer/storage
	fowners observer:observer /var/lib/observer /var/lib/observer/storage
}