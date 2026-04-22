from setuptools import find_packages, setup

package_name = 'open_manipulator_x_teaching'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='autonomous-lab',
    maintainer_email='yadav.1@iitj.ac.in',
    description='TODO: Package description',
    license='TODO: License declaration',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'kinesthetic_teaching = open_manipulator_x_teaching.kinesthetic_teaching:main'
        ],
    },
)
