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

RDEPEND="
	dev-lang/python:3.14=
	dev-python/jinja2
	dev-python/bottle
	dev-python/requests
	dev-python/pyyaml
	dev-python/python-systemd
	acct-user/observer
"
# acct-user.eclass: BDEPEND because src_install's fowners must resolve the
# service user at build time; pytest powers the unit-test layer of src_test.
BDEPEND="
	acct-user/observer
	dev-python/pytest
"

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
	cat > "${T}/observer" <<-EOF
		#!/usr/bin/${EPYTHON}
		import runpy
		runpy.run_module('observer', run_name='__main__', alter_sys=True)
	EOF
	dobin "${T}/observer"

	# Bundled examples travel as package documentation.
	dodoc -r examples

	# System configuration and templates under /etc, which is
	# CONFIG_PROTECTED: administrator edits survive upgrades. The config is
	# group-readable only because it will hold the real bot token.
	insinto /etc/observer
	doins -r "${FILESDIR}/templates"
	insopts -m0640 -gobserver
	doins "${FILESDIR}/config.yaml"

	systemd_dounit "${FILESDIR}/observer.service"

	# State directory the service writes session storage into, kept across
	# upgrades and owned by the service user.
	keepdir /var/lib/observer/storage
	fowners observer:observer /var/lib/observer /var/lib/observer/storage
}