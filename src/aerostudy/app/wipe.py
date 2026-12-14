"""Delete all AeroStudy data from the command line: ``python -m aerostudy.app.wipe``.

Used only by the uninstaller, after the user chose « tout supprimer » and typed the
confirmation word. The same safety checks as the in-app deletion apply
(:func:`aerostudy.security.data_control.check_deletable`).
Exit code: 0 when everything is gone, 1 when refused or when files remain.
"""

from __future__ import annotations

import sys

from aerostudy.core.errors import AeroStudyError
from aerostudy.core.i18n import Translator
from aerostudy.core.paths import AppPaths
from aerostudy.security.data_control import delete_all_data


def main() -> int:
    tr = Translator()
    data_dir = AppPaths.from_environment().data_dir
    if not data_dir.exists():
        return 0
    try:
        leftovers = delete_all_data(data_dir)
    except AeroStudyError as error:
        print(tr.t(error.message_key, **error.params))
        return 1
    for path in leftovers:
        print(tr.t("privacy.deleted_partly", path=str(path)))
    return 1 if leftovers else 0


if __name__ == "__main__":
    sys.exit(main())
