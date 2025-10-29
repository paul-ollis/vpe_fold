"""Core code."""
from __future__ import annotations

from array import array
from contextlib import suppress
from functools import partial

import vpe
from vpe import vim
from vpe_sitter.listen import AffectedLines, ConditionCode, Listener

log = partial(vpe.call_soon, print)


class Folder:
    """An object that maintains folding for buffer."""

    def __init__(self, buf: vpe.Buffer, listener: Listener):
        self.buf = buf
        self.listener = listener
        self.item_type_code = 'I'
        for self.array_code in 'IHL':
            if array(self.array_code).itemsize == 4:            # noqa: PLR2004
                break
        self.folds: array = array(self.array_code)
        log(f'Fold entry size {self.folds.itemsize}')

        # TODO:
        #     This is a gotcha. Setting the listener will immediately invoke
        #     the callback. So it must be after the 'self.folds... = ' above.
        #
        #     I think VPE-Listener should perhaps use vpe.call_soon.
        self.listener.add_parse_complete_callback(self.handle_condition)

    def handle_condition(
            self, code: ConditionCode, _affected_lines: AffectedLines) -> None:
        """Take action when the buffer's code tree has changed.

        This is the callback that the VPE-Sitter `Listener` invokes when a
        significant condition occurs.
        """
        rebuild = False
        match code:
            case ConditionCode.NEW_CLEAN_TREE:
                rebuild = True

            case ConditionCode.NEW_OUT_OF_DATE_TREE:
                rebuild = True

        if rebuild:
            self.folds = self.build_folds()

    def build_folds(self) -> array:
        """Build a simple dictionary for fold levels."""
        def process_children(level: int) -> None:
            """Process all children of a syntax node."""
            if not cursor.goto_first_child():
                return
            while True:
                node = cursor.node
                match = node.type in fold_node_types
                if match:
                    start, end = node.start_point[0], node.end_point[0]
                    match = end - start > 0
                if match:
                    for n in range(start + 1, end + 2):
                        folds[n] = level
                    process_children(level + 1)
                else:
                    process_children(level)
                if not cursor.goto_next_sibling():
                    cursor.goto_parent()
                    break

        folds = array(self.array_code, (0 for _ in range(len(self.buf) + 1)))
        cursor = self.listener.tree.walk()
        process_children(1)
        return folds


#: A lookup for all the SyntaxTree node types that can be folded.
#:
#: Currently this is just based on Python because it is what I have been using
#: for testing. It should be something more configurable. NeoVim uses a form of
#: SCM file.
fold_node_types: set[str] = {
    'class_definition',
    'function_definition',
}


def vpe_fold_level() -> int:
    """Calculate a fold level."""
    current = vim.current
    if current.window.options.foldexpr != 'VPE_FoldLevel()':
        return 0

    store = current.buffer.retrieve_store('vpe-fold')
    if store is not None and store.folder is not None:
        with suppress(IndexError):
            return store.folder.folds[vim.vvars.lnum]
    return 0


# We need to set ``foldexpr`` for any window in which folding is enabled. This
# needs to be a Vimscript expression and, since this will be be evaluated a
# lot, a compiled Vim9 script function is a good idea. We could use the VPE
# callback machinery, but the it is best to avoid the extra layers of code in
# this case.
fold_expr_code = '''
def VPE_FoldLevel(): any
    return py3eval('vpe_fold_level()')
enddef
'''
vpe.vim.command('py3 from vpe_fold.core import vpe_fold_level')
vpe.vim.command(fold_expr_code.lstrip())
