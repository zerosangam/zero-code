#include <stdio.h>

int main()
{
    float k;
    printf("Enter your K.M\n");
    scanf("%f", &k);
    int meters= k*1000;
    printf("The K.M into meters is : %d \n",meters);

    return 0;
}