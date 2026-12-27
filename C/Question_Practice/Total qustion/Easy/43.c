#include <stdio.h>

int main()
{
    int a,sum=0;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i = 1;
    while (i <= a)
    {
        sum= sum+i;
        i = i + 1;
    }
    printf("The total sum of number = %d \n",sum);
    return 0;
}