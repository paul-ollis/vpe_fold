"""Provide folding using syntax trees.

This plugin provides folding using syntax trees as provided by
VPE-Sitter, for each buffer that has a supported language.

Dependencies:
    vim-vpe    - The Vim Python Extensions.
    vpe_sitter - Attaches and maintains the parse tree for each buffer.
"""
from __future__ import annotations

from functools import partial
from typing import ClassVar, TYPE_CHECKING

import vpe
import vpe_sitter
from vpe import vim
from vpe.user_commands import Namespace, TopLevelSubcommandHandler
from vpe_fold import core

if TYPE_CHECKING:
    from vpe_sitter.listen import Listener

log = partial(vpe.call_soon, print)


class Plugin(TopLevelSubcommandHandler):
    """The plug-in."""

    subcommands: ClassVar = {
        'on': (
            ':simple', 'Turn on folding for the current window.'),
        'off': (
            ':simple', 'Turn off folding for the current window.'),
    }

    def handle_on(self, _args: Namespace) -> None:
        """Execute the 'Tfold on' command."""
        self._handle_on_off(enable=True)

    def handle_off(self, _args: Namespace) -> None:
        """Execute the 'Tfold off' command."""
        self._handle_on_off(enable=False)

    def _handle_on_off(self, *, enable: bool) -> None:
        """Execute the 'Tfold on/off' command."""
        buf = vim.current.buffer
        store = buf.retrieve_store('vpe-fold')
        if store is None or store.folder is None:
            # Request that the VPE-Sitter plugin starts managing a syntax tree
            # for the buffer. If the buffer's filetype is supported, a
            # tree_sitter `Listener` will be attached to the buffer.
            if msg := vpe_sitter.treesit_current_buffer():
                vpe.error_msg(msg)
                return

            # Create a Folder object, connected to the buffer's `Listener` and
            # add to the buffer store.
            buf = vim.current.buffer
            listener: Listener = buf.store('tree-sitter').listener
            store = buf.store('vpe-fold')
            store.folder = core.Folder(buf, listener)

        options = vim.current.window.options
        if enable:
            options.foldmethod = 'expr'
            options.foldexpr = 'VPE_FoldLevel()'
            options.foldenable = True
            options.foldcolumn = 4
        else:
            # TODO:
            #     This does not seem to remove the folds that Vim has created.
            #     Actually I am not sure what would be appropriate behaviour.
            options.foldmethod = 'manual'
            options.foldexpr = ''


app = Plugin('Tfold')
