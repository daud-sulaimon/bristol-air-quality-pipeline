{# The measured columns in raw.readings. The pollutants seed describes each one. #}
{% macro measurement_columns() %}
    {{ return(['nox', 'no2', 'no', 'pm10', 'pm2_5', 'o3']) }}
{% endmacro %}
