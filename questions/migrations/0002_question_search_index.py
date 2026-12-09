from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.operations import AddIndexConcurrently
from django.contrib.postgres.search import SearchVector
from django.db import migrations


class Migration(migrations.Migration):
    atomic = False
    dependencies = [('questions', '0001_initial')]

    operations = [
        AddIndexConcurrently(
            model_name='question',
            index=GinIndex(
                SearchVector('title', config='russian', weight='A')
                + SearchVector('text', config='russian', weight='B'),
                name='question_search_gin',
            ),
        ),
    ]
