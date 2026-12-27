#include <stdio.h>

int main()
{
    int c;
    printf("Enter your  temperature from Celsius : \n");
    scanf("%d", &c);

    float F=9/5*c+32;
    printf("The temperature from Celsius : %f",F);

    return 0;
}