from setuptools import setup, find_packages

package_name = 'nsn_social_navigation'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(include=[package_name, f'{package_name}.*']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Cascade',
    maintainer_email='cascade@example.com',
    description='Neuro-Symbolic Social Navigation Project',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'move_hospital_staff = nsn_social_navigation.scripts.move_hospital_staff:main',
            'run_mall_trials = nsn_social_navigation.scripts.run_mall_trials:main',
            'test_sensors = nsn_social_navigation.scripts.test_sensors:main',
            'record_predicate_data = nsn_social_navigation.scripts.record_predicate_data:main',
            'hrl_control_node = nsn_social_navigation.scripts.hrl_control_node:main',
        ],
    },
)

