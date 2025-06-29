

from typing import List, Dict, Tuple

from PySide6.QtWidgets import (
    QGroupBox,
    QVBoxLayout,
    QLabel,
    QHBoxLayout,
)


def make_property_group(
    title: str,
    props: List[str],
) -> Tuple[QGroupBox, Dict[str, QLabel]]:


    group_box = QGroupBox(title)
    layout = QVBoxLayout(group_box)


    value_labels: Dict[str, QLabel] = {}

    for prop_name in props:
        row_layout = QHBoxLayout()

        name_label = QLabel(prop_name)
        name_label.setObjectName(f"label_{prop_name}")

        value_label = QLabel("-")
        value_label.setObjectName(f"value_{prop_name}")

        value_labels[prop_name] = value_label

        row_layout.addWidget(name_label)
        row_layout.addWidget(value_label)
        row_layout.addStretch(1)

        layout.addLayout(row_layout)

    return group_box, value_labels