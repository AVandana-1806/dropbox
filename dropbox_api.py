            f"WHERE \"sub_org.id\" = '{org_id}' AND \"env.id\" = '{env_id}' AND \"deployment.id\" IN ({ids}) "

            f"AND \"{APP_ATTR}\" IN ({', '.join(repr(e) for e in entity_ids)})"
